from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

Status = Literal["supported", "partial", "unverified"]


class ResearchRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class Claim(BaseModel):
    text: str
    heading: str
    status: Status
    reason: str = ""
    quote: str | None = None
    source_url: str | None = None
    source_title: str | None = None
    snippet_only: bool = False
    key: bool = False


class Score(BaseModel):
    supported: int
    partial: int
    unverified: int
    total: int
    percent: int | None  # None when there are no claims


class Report(BaseModel):
    question: str
    title: str
    claims: list[Claim]
    score: Score
    sources: list[dict[str, str]]
    notes: list[str]
