import asyncio
import json

import httpx
import pytest

from app.config import Settings
from app.graph import RunFailed
from app.limits import LimitReached, RunGate, RunQuota
from app.main import create_app
from app.schemas import Report, Score

REPORT = Report(
    question="q", title="t", claims=[], sources=[], notes=[],
    score=Score(supported=0, partial=0, unverified=0, total=0, percent=None),
)  # fmt: skip
URL = "/api/research/stream"
ASK = {"question": "How do bridges stay up?"}


class FakeResearch:
    def __init__(self, hold=None, error=None):
        self.hold, self.error, self.cancelled = hold, error, False
        self.emit = lambda *a: None

    async def run(self, question):
        self.emit("plan", 1)
        try:
            if self.hold:
                await self.hold.wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        if self.error:
            raise self.error
        return REPORT


def make(research=None, **settings):
    settings = {"llm_api_key": "k", "tavily_api_key": "k", **settings}
    app = create_app(Settings(_env_file=None, **settings), lambda: research or FakeResearch())
    return app, httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test")


def events(text):
    blocks = [b.split("\n") for b in text.strip().split("\n\n") if b.startswith("event:")]
    return [(b[0][7:], json.loads(b[1][6:])) for b in blocks]


async def test_health_works_without_keys():
    _, client = make(llm_api_key="", tavily_api_key="")
    assert (await client.get("/health")).json()["status"] == "healthy"


async def test_missing_key_is_503_and_uses_no_quota():
    app, client = make(tavily_api_key="")
    response = await client.post(URL, json=ASK)
    assert response.status_code == 503
    assert "TAVILY" not in response.text
    assert not app.state.quota.all_runs and not app.state.gate.tickets


@pytest.mark.parametrize("question", ["", "  a  ", "x" * 301, None])
async def test_bad_questions_are_422_and_use_no_quota(question):
    app, client = make()
    assert (await client.post(URL, json={"question": question})).status_code == 422
    assert not app.state.quota.all_runs


async def test_stream_reports_stages_then_result_and_frees_the_slot():
    app, client = make()
    response = await client.post(URL, json=ASK)
    assert response.headers["content-type"].startswith("text/event-stream")
    assert [name for name, _ in events(response.text)] == ["stage", "result"]
    assert app.state.gate.tickets == []


@pytest.mark.parametrize(
    ("error", "shown"), [(RunFailed("Search is down."), "Search is down."), (ValueError("secret detail"), "Something")]
)
async def test_errors_are_streamed_without_internal_details(error, shown):
    app, client = make(FakeResearch(error=error))
    text = (await client.post(URL, json=ASK)).text
    assert events(text)[-1][0] == "error" and shown in text
    assert "secret detail" not in text
    assert app.state.gate.tickets == []


async def test_hourly_limit_returns_429_per_visitor():
    _, client = make(runs_per_ip_per_hour=1, client_ip_header="CF-Connecting-IP")
    first, second = {"CF-Connecting-IP": "1.1.1.1"}, {"CF-Connecting-IP": "2.2.2.2"}
    assert (await client.post(URL, json=ASK, headers=first)).status_code == 200
    blocked = await client.post(URL, json=ASK, headers=first)
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 3500
    assert (await client.post(URL, json=ASK, headers=second)).status_code == 200


async def test_ip_header_is_ignored_unless_configured():
    _, client = make(runs_per_ip_per_hour=1)
    assert (await client.post(URL, json=ASK, headers={"X-Forwarded-For": "1.1.1.1"})).status_code == 200
    assert (await client.post(URL, json=ASK, headers={"X-Forwarded-For": "2.2.2.2"})).status_code == 429


async def test_full_queue_is_503_and_waiting_run_starts_next():
    hold = asyncio.Event()
    app, client = make(FakeResearch(hold=hold), max_waiting_runs=1, heartbeat_seconds=0.05)
    first = asyncio.create_task(client.post(URL, json=ASK))
    await asyncio.sleep(0.05)
    second = asyncio.create_task(client.post(URL, json=ASK))
    await asyncio.sleep(0.15)
    full = await client.post(URL, json=ASK)
    assert full.status_code == 503 and "retry-after" in full.headers
    hold.set()
    assert ": heartbeat" in (await first).text
    names = [name for name, _ in events((await second).text)]
    assert names == ["queued", "stage", "result"]
    assert app.state.gate.tickets == []


@pytest.mark.parametrize("before_first_byte", [True, False])
async def test_disconnect_cancels_the_run_and_frees_the_slot(before_first_byte):
    research = FakeResearch(hold=asyncio.Event())
    app, _ = make(research)
    body, asked = json.dumps(ASK).encode(), False
    gone = asyncio.Event()

    async def receive():
        nonlocal asked
        if not asked:
            asked = True
            return {"type": "http.request", "body": body, "more_body": False}
        await gone.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        if before_first_byte:
            raise OSError("socket closed")
        if b"event: stage" in message.get("body", b""):
            gone.set()

    scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "method": "POST", "path": URL,
        "raw_path": URL.encode(), "query_string": b"", "root_path": "", "scheme": "http", "http_version": "1.1",
        "headers": [(b"content-type", b"application/json")], "client": ("9.9.9.9", 1), "server": ("test", 80),
    }  # fmt: skip
    try:
        await asyncio.wait_for(app(scope, receive, send), 3)
    except TimeoutError:
        raise
    except Exception:
        assert before_first_byte
    assert app.state.gate.tickets == []
    assert research.cancelled is not before_first_byte


async def test_cors_allows_only_listed_sites():
    _, client = make(allowed_origins="https://good.test/, http://localhost:3000")
    good = await client.get("/health", headers={"Origin": "https://good.test"})
    bad = await client.get("/health", headers={"Origin": "https://evil.test"})
    assert good.headers["access-control-allow-origin"] == "https://good.test"
    assert "access-control-allow-credentials" not in good.headers
    assert "access-control-allow-origin" not in bad.headers


def test_daily_limit_and_expiry():
    quota = RunQuota(per_ip_hour=5, per_day=2)
    quota.take("a", now=0)
    quota.take("b", now=1)
    with pytest.raises(LimitReached):
        quota.take("c", now=2)
    quota.take("c", now=86401)
    assert set(quota.by_ip) == {"c"}


def test_queue_positions():
    gate = RunGate(active=1, waiting=2)
    a, b, c = gate.enter(), gate.enter(), gate.enter()
    assert [t.position for t in (a, b, c)] == [0, 1, 2]
    a.release()
    a.release()
    assert [b.position, c.position] == [0, 1]


def test_groq_key_name_also_works(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "from-groq")
    assert Settings(_env_file=None).llm_api_key == "from-groq"
