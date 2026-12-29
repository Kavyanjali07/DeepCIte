"""Small client for any OpenAI-style chat endpoint, with per-model quota tracking."""

import asyncio
import json
import logging
import time
from collections import deque

import httpx
from pydantic import BaseModel, ValidationError

from .config import Settings

log = logging.getLogger("quotebound.llm")


class LLMError(Exception):
    """The provider failed or returned something unusable."""


class OutOfTime(LLMError):
    """Waiting for quota, or the call itself, would pass the run deadline."""


class QuotaWindow:
    """Tracks one model's requests and tokens over the last 60 seconds."""

    def __init__(self, tokens_per_minute: int, requests_per_minute: int) -> None:
        self.tpm = tokens_per_minute
        self.rpm = requests_per_minute
        self.calls: deque[list[float]] = deque()  # [time, tokens]
        self.blocked_until = 0.0

    def wait_needed(self, tokens: int, now: float) -> float:
        while self.calls and now - self.calls[0][0] >= 60:
            self.calls.popleft()
        wait = max(0.0, self.blocked_until - now)
        used, count = sum(c[1] for c in self.calls), len(self.calls)
        for started, spent in self.calls:
            if used + tokens <= self.tpm and count < self.rpm:
                break
            wait = max(wait, started + 60 - now)
            used -= spent
            count -= 1
        return wait


class LLM:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.settings = settings
        self.windows: dict[str, QuotaWindow] = {}
        self.client = httpx.AsyncClient(
            base_url=settings.llm_base_url.rstrip("/") + "/",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            transport=transport,
        )

    async def aclose(self) -> None:
        await self.client.aclose()

    async def ask[T: BaseModel](
        self, model: str, system: str, user: str, schema: type[T], *, max_tokens: int, deadline: float
    ) -> T:
        """Ask for JSON and validate it. Up to 3 attempts, all inside the deadline."""
        s = self.settings
        window = self.windows.setdefault(model, QuotaWindow(s.llm_tokens_per_minute, s.llm_requests_per_minute))
        estimate = (len(system) + len(user)) // 4 + max_tokens
        if estimate > window.tpm:
            raise LLMError("One request is larger than the per-minute token limit")
        payload = {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0,
            "max_completion_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        if s.llm_reasoning_effort:
            payload["reasoning_effort"] = s.llm_reasoning_effort

        problem = "no response"
        for attempt in range(3):
            wait = window.wait_needed(estimate, time.monotonic())
            if time.monotonic() + wait >= deadline:
                raise OutOfTime("Not enough time left for this model call")
            if wait:
                log.info("model=%s waiting %.1fs for quota", model, wait)
                await asyncio.sleep(wait)
            entry = [time.monotonic(), float(estimate)]
            window.calls.append(entry)
            timeout = min(45.0, deadline - time.monotonic())
            try:
                async with asyncio.timeout(timeout):
                    response = await self.client.post("chat/completions", json=payload, timeout=timeout)
            except (httpx.HTTPError, TimeoutError) as exc:
                problem = type(exc).__name__
                continue

            if response.status_code == 429:
                entry[1] = 0
                window.blocked_until = time.monotonic() + _retry_after(response, attempt)
                problem = "rate limited"
                continue
            if response.status_code >= 500:
                await asyncio.sleep(min(2**attempt, max(0.0, deadline - time.monotonic())))
                problem = f"HTTP {response.status_code}"
                continue
            try:
                data = response.json()
                if response.status_code != 200:
                    code = (data.get("error") or {}).get("code")
                    problem = f"HTTP {response.status_code} {code}"
                    if code == "json_validate_failed":
                        continue
                    raise LLMError(f"Provider rejected the request: {problem}")
                usage = data.get("usage") or {}
                if usage.get("total_tokens"):
                    entry[1] = float(usage["total_tokens"])
                log.info("model=%s tokens=%s", model, usage.get("total_tokens"))
                return schema.model_validate(json.loads(data["choices"][0]["message"]["content"]))
            except (ValueError, KeyError, IndexError, TypeError, AttributeError, ValidationError) as exc:
                problem = f"unusable answer ({type(exc).__name__})"
        raise LLMError(f"Model call failed: {problem}")


def _retry_after(response: httpx.Response, attempt: int) -> float:
    try:
        return max(0.0, float(response.headers["retry-after"]))
    except (KeyError, ValueError):
        return 2.0 ** (attempt + 1)
