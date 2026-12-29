import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.types import Receive, Scope, Send

from .config import Settings, get_settings
from .graph import Research, RunFailed
from .limits import LimitReached, RunGate, RunQuota, Ticket
from .llm import LLM
from .schemas import ResearchRequest
from .search import Search

VERSION = "1.0.0"
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("quotebound")


def sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class RunStream(StreamingResponse):
    """Always frees the queue place, even if the visitor leaves before the first byte."""

    def __init__(self, content: AsyncIterator[str], ticket: Ticket) -> None:
        super().__init__(
            content,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
        )
        self.content, self.ticket = content, ticket

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.ticket.release()
            await self.content.aclose()  # type: ignore[attr-defined]


def client_ip(request: Request, header: str) -> str:
    if header and (value := request.headers.get(header, "").strip()):
        return value[:64]
    return request.client.host if request.client else "unknown"


async def stream_run(question: str, ticket: Ticket, research: Research, heartbeat: float) -> AsyncIterator[str]:
    async def next_or_beat(waitable: Callable[[], Any]) -> Any:
        try:
            return await asyncio.wait_for(waitable(), heartbeat)
        except TimeoutError:
            return None

    while ticket.position > 0:
        yield sse("queued", {"position": ticket.position})
        while not await next_or_beat(ticket.moved.wait):
            yield ": heartbeat\n\n"
        ticket.moved.clear()

    events: asyncio.Queue[str | None] = asyncio.Queue()
    research.emit = lambda stage, round_: events.put_nowait(sse("stage", {"name": stage, "round": round_}))

    async def work() -> None:
        try:
            report = await research.run(question)
            events.put_nowait(sse("result", report.model_dump()))
        except RunFailed as exc:
            events.put_nowait(sse("error", {"message": str(exc)}))
        except Exception:
            log.exception("run failed")
            events.put_nowait(sse("error", {"message": "Something went wrong during research. Try again."}))
        finally:
            events.put_nowait(sse("end", {}))

    task = asyncio.create_task(work())
    try:
        while True:
            event = await next_or_beat(events.get)
            if event is None:
                yield ": heartbeat\n\n"
                continue
            if event.startswith("event: end"):
                return
            yield event
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


def create_app(settings: Settings | None = None, make_research: Callable[[], Research] | None = None) -> FastAPI:
    settings = settings or get_settings()
    llm: LLM | None = None
    search: Search | None = None

    def default_research() -> Research:
        nonlocal llm, search
        llm = llm or LLM(settings)  # shared, so quota tracking spans runs
        search = search or Search(settings.tavily_api_key)
        return Research(settings, llm, search)

    build = make_research or default_research

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        for client in (llm, search):
            if client:
                await client.aclose()

    app = FastAPI(title="Quotebound", version=VERSION, lifespan=lifespan)
    app.state.gate = RunGate(settings.max_active_runs, settings.max_waiting_runs)
    app.state.quota = RunQuota(settings.runs_per_ip_per_hour, settings.runs_per_day)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Retry-After"],
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "healthy", "version": VERSION}

    @app.post("/api/research/stream", response_model=None)
    async def research_stream(body: ResearchRequest, request: Request) -> StreamingResponse | JSONResponse:
        if settings.missing_keys:
            log.error("missing settings: %s", ", ".join(settings.missing_keys))
            return JSONResponse({"detail": "Live research is not set up on this server yet."}, 503)
        try:
            ticket = app.state.gate.enter()
        except LimitReached as exc:
            return JSONResponse({"detail": str(exc)}, 503, {"Retry-After": str(exc.retry_after)})
        try:
            app.state.quota.take(client_ip(request, settings.client_ip_header))
            stream = stream_run(body.question, ticket, build(), settings.heartbeat_seconds)
        except LimitReached as exc:
            ticket.release()
            return JSONResponse({"detail": str(exc)}, 429, {"Retry-After": str(exc.retry_after)})
        except Exception:
            ticket.release()
            raise
        return RunStream(stream, ticket)

    return app


app = create_app()
