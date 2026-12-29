import time

import pytest

from app import graph
from app.config import Settings
from app.graph import Research, RunFailed, score
from app.llm import OutOfTime
from app.safe_fetch import FetchError, Page
from app.schemas import Claim
from app.search import SearchError

Q1 = "The bridge opened to the public in May of 1937 after four years."
Q2 = "Its main span measures one thousand two hundred and eighty metres in length."
Q3 = "Workers painted the towers in a colour called international orange that year."


class FakeSearch:
    def __init__(self, fail=False):
        self.fail, self.queries = fail, []

    async def find(self, query):
        self.queries.append(query)
        if self.fail:
            raise SearchError("down")
        n = len(self.queries)
        return [{"url": f"https://site{n}.test/", "title": f"Site {n}", "snippet": f"Snippet {n}. {Q1}"}]


class FakeLLM:
    """Answers by step. `prompts` keeps what each step was sent."""

    def __init__(self, **answers):
        self.answers, self.prompts = answers, []

    async def ask(self, model, system, user, schema, *, max_tokens, deadline):
        names = {graph.PLAN: "plan", graph.EXTRACT: "extract", graph.WRITE: "write",
                 graph.VERIFY: "verify", graph.RECHECK: "recheck"}  # fmt: skip
        step = names[system]
        self.prompts.append((step, user))
        answer = self.answers[step]
        if isinstance(answer, list):
            answer = answer.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return schema.model_validate(answer)


def quotes(*pairs):
    return {"quotes": [{"source": s, "quote": q} for s, q in pairs]}


def verdicts(**kinds):
    return {"verdicts": [{"claim": c, "verdict": v} for c, v in kinds.items()]}


PLAN = {"queries": ["one", "two"]}
WRITE = {
    "title": "The bridge",
    "claims": [
        {"heading": "History", "text": "It opened in 1937.", "evidence": "E1"},
        {"heading": "Size", "text": "The span is 1,280 m.", "evidence": "E2"},
    ],
}


async def page(url):
    return Page(url, "", f"{Q1} {Q2} {Q3} " + "Padding text. " * 20)


def research(llm, search=None, fetch=page, **settings):
    stages = []
    r = Research(Settings(_env_file=None, **settings), llm, search or FakeSearch(), fetch)
    r.emit = lambda name, round_: stages.append((name, round_))
    return r, stages


async def test_clean_run_needs_no_second_search():
    llm = FakeLLM(
        plan=PLAN, extract=quotes(("S1", Q1), ("S2", Q2)), write=WRITE, verify=verdicts(C1="supported", C2="partial")
    )
    r, stages = research(llm)
    report = await r.run("Tell me about the bridge")
    assert [c.status for c in report.claims] == ["supported", "partial"]
    assert report.claims[0].quote == Q1 and report.claims[0].source_url == "https://site1.test/"
    assert report.score.percent == 50
    assert [s for s, _ in stages] == ["plan", "search", "read", "extract", "write", "verify", "finalise"]


async def test_fake_short_and_misattributed_quotes_are_dropped():
    async def split(url):
        return Page(url, "", (Q1 if "site1" in url else Q2) + " Padding text." * 20)

    bad = quotes(
        ("S1", "This sentence was never written on the page at all."),
        ("S1", "in May of 1937"),
        ("S1", Q2),
        ("S9", Q1),
        ("S1", Q1),
    )
    write = {"title": "T", "claims": [WRITE["claims"][0]]}
    llm = FakeLLM(plan=PLAN, extract=bad, write=write, verify=verdicts(C1="supported"))
    r, _ = research(llm, fetch=split)
    report = await r.run("bridge question")
    sent = next(user for step, user in llm.prompts if step == "write")
    assert sent.count('"id"') == 1
    assert "4 suggested quote(s)" in report.notes[0]


async def test_unsupported_claim_gets_one_retry_and_new_evidence():
    llm = FakeLLM(
        plan=PLAN,
        extract=[quotes(("S1", Q1), ("S2", Q2)), quotes(("S3", Q3))],
        write=WRITE,
        verify=verdicts(C1="supported", C2="unsupported"),
        recheck={"verdicts": [{"claim": "C2", "verdict": "supported", "evidence": "E3", "reason": "ok"}]},
    )
    search = FakeSearch()
    r, stages = research(llm, search)
    report = await r.run("bridge question")
    assert search.queries[2:] == ["The span is 1,280 m."]
    assert report.claims[1].status == "supported" and report.claims[1].quote == Q3
    assert stages.count(("search", 2)) == 1 and stages[-1] == ("finalise", 2)


async def test_retry_happens_only_once_then_claim_is_unverified():
    llm = FakeLLM(
        plan=PLAN,
        extract=[quotes(("S1", Q1), ("S2", Q2)), quotes(("S3", Q3))],
        write=WRITE,
        verify=verdicts(C1="supported"),  # no verdict for C2 counts as unsupported
        recheck=verdicts(C2="supported"),  # no evidence id, so it must not count
    )
    r, stages = research(llm)
    report = await r.run("bridge question")
    assert report.claims[1].status == "unverified"
    assert sum(1 for name, _ in stages if name == "search") == 2


async def test_no_time_for_retry_marks_claims_unverified():
    llm = FakeLLM(
        plan=PLAN,
        extract=quotes(("S1", Q1), ("S2", Q2)),
        write=WRITE,
        verify=verdicts(C1="supported", C2="unsupported"),
    )
    r, stages = research(llm, run_deadline_seconds=graph.RETRY_NEEDS_SECONDS - 1)
    report = await r.run("bridge question")
    assert report.claims[1].status == "unverified"
    assert ("search", 2) not in stages
    assert any("no time" in n for n in report.notes)


async def test_quota_running_out_during_retry_keeps_the_report():
    llm = FakeLLM(
        plan=PLAN,
        extract=[quotes(("S1", Q1), ("S2", Q2)), OutOfTime()],
        write=WRITE,
        verify=verdicts(C1="supported", C2="unsupported"),
    )
    r, _ = research(llm)
    report = await r.run("bridge question")
    assert [c.status for c in report.claims] == ["supported", "unverified"]


async def test_blocked_page_uses_labelled_snippet():
    async def blocked(url):
        raise FetchError("no")

    llm = FakeLLM(
        plan=PLAN,
        extract=quotes(("S1", Q1)),
        write={"title": "T", "claims": [WRITE["claims"][0]]},
        verify=verdicts(C1="supported"),
    )
    r, _ = research(llm, fetch=blocked)
    assert (await r.run("bridge question")).claims[0].snippet_only


async def test_no_evidence_gives_no_claims_and_no_percentage():
    llm = FakeLLM(plan=PLAN, extract=quotes())
    r, _ = research(llm)
    report = await r.run("bridge question")
    assert report.claims == [] and report.score.percent is None


async def test_claim_with_invented_evidence_id_is_unverified():
    write = {"title": "T", "claims": [{"heading": "H", "text": "Invented.", "evidence": "E99"}]}
    llm = FakeLLM(plan=PLAN, extract=[quotes(("S1", Q1)), quotes()], write=write)
    r, _ = research(llm)
    claim = (await r.run("bridge question")).claims[0]
    assert claim.status == "unverified" and claim.quote is None


async def test_failures_have_safe_messages():
    with pytest.raises(RunFailed, match="search"):
        await research(FakeLLM(plan=PLAN), FakeSearch(fail=True))[0].run("bridge question")
    with pytest.raises(RunFailed, match="too long"):
        await research(FakeLLM(plan=OutOfTime()))[0].run("bridge question")


async def test_deadline_starts_when_the_run_starts():
    r, _ = research(FakeLLM(plan=PLAN, extract=quotes()))
    await r.run("bridge question")
    assert r.deadline - time.monotonic() > 115


def test_score_never_rounds_up():
    def claim(status):
        return Claim(text="t", heading="h", status=status)

    assert score([claim("supported")] * 199 + [claim("partial")]).percent == 99
    assert score([]).percent is None


async def test_writer_marks_at_most_two_key_points():
    write = {
        "title": "The bridge",
        "claims": [
            {"heading": "History", "text": "It opened in 1937.", "evidence": "E1", "key": True},
            {"heading": "Size", "text": "The span is 1,280 m.", "evidence": "E2", "key": True},
            {"heading": "Paint", "text": "Towers are orange.", "evidence": "E3", "key": True},
            {"heading": "Paint", "text": "No key given.", "evidence": "E3"},
        ],
    }
    llm = FakeLLM(
        plan=PLAN,
        extract=quotes(("S1", Q1), ("S2", Q2), ("S1", Q3)),
        write=write,
        verify=verdicts(C1="supported", C2="partial", C3="supported", C4="supported"),
    )
    r, _ = research(llm)
    report = await r.run("Tell me about the bridge")
    # The key mark is passed on as it is. The screen decides what goes in the short answer.
    assert [c.key for c in report.claims] == [True, True, False, False]
    assert [c.status for c in report.claims] == ["supported", "partial", "supported", "supported"]
    assert "short_answer" not in report.model_dump()
