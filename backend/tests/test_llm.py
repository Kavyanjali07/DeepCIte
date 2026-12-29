import json
import time

import httpx
import pytest
from pydantic import BaseModel

from app.config import Settings
from app.llm import LLM, LLMError, OutOfTime, QuotaWindow


class Answer(BaseModel):
    n: int


def ok(content, tokens=50):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {"total_tokens": tokens}})


def client(*responses, **settings):
    queue = list(responses)
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return queue.pop(0)

    settings = {"llm_api_key": "test", "llm_requests_per_minute": 100, **settings}
    return LLM(Settings(_env_file=None, **settings), httpx.MockTransport(handler)), seen


async def ask(llm, seconds=30.0, max_tokens=100):
    return await llm.ask("m", "sys", "user", Answer, max_tokens=max_tokens, deadline=time.monotonic() + seconds)


async def test_valid_answer_and_real_usage_recorded():
    llm, seen = client(ok('{"n": 3}', tokens=77))
    assert (await ask(llm)).n == 3
    assert llm.windows["m"].calls[0][1] == 77
    assert seen[0]["reasoning_effort"] == "low"


async def test_reasoning_effort_can_be_left_out():
    llm, seen = client(ok('{"n": 3}'), llm_reasoning_effort="")
    await ask(llm)
    assert "reasoning_effort" not in seen[0]


async def test_bad_json_is_retried_then_fails():
    llm, seen = client(ok("nope"), ok('{"n": 5}'))
    assert (await ask(llm)).n == 5
    llm, seen = client(ok("nope"), ok("[]"), ok('{"x": 1}'))
    with pytest.raises(LLMError):
        await ask(llm)
    assert len(seen) == 3


async def test_retry_after_is_honoured():
    llm, _ = client(httpx.Response(429, headers={"retry-after": "0.2"}), ok('{"n": 1}'))
    start = time.monotonic()
    await ask(llm)
    assert time.monotonic() - start >= 0.2


async def test_long_quota_wait_gives_up_instead_of_passing_the_deadline():
    llm, seen = client(httpx.Response(429, headers={"retry-after": "60"}))
    start = time.monotonic()
    with pytest.raises(OutOfTime):
        await ask(llm, seconds=5)
    assert time.monotonic() - start < 1
    assert len(seen) == 1


async def test_rejected_key_is_not_retried():
    llm, seen = client(httpx.Response(401, json={"error": {"code": "invalid_api_key"}}))
    with pytest.raises(LLMError):
        await ask(llm)
    assert len(seen) == 1


async def test_oversized_request_is_refused_before_sending():
    llm, seen = client()
    with pytest.raises(LLMError):
        await ask(llm, max_tokens=9000)
    assert seen == []


def test_window_waits_for_tokens_and_requests():
    window = QuotaWindow(tokens_per_minute=1000, requests_per_minute=2)
    window.calls.extend([[0.0, 600.0], [10.0, 300.0]])
    assert window.wait_needed(50, now=20) == 40  # two requests used, the first expires at 60
    window.rpm = 10
    assert window.wait_needed(50, now=20) == 0
    assert window.wait_needed(800, now=20) == 50  # both must expire
