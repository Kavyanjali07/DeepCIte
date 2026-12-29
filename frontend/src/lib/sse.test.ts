import { describe, expect, it } from "vitest";

import { NO_PROVEN_ANSWER, NO_SINGLE_ANSWER, shortAnswer } from "./report";
import sample from "./sample.json";
import { createParser, safeHref } from "./sse";
import type { Claim, Report, Status } from "./types";

describe("createParser", () => {
  it("joins events that arrive in pieces", () => {
    const parse = createParser();
    expect(parse('event: stage\ndata: {"name":"pl')).toEqual([]);
    expect(parse('an","round":1}\n\nevent: queued\ndata: {"position":2}\n\n')).toEqual([
      { type: "stage", name: "plan", round: 1 },
      { type: "queued", position: 2 },
    ]);
  });

  it("skips heartbeats and unknown events", () => {
    expect(createParser()(": heartbeat\n\nevent: other\ndata: {}\n\n")).toEqual([]);
  });
});

describe("safeHref", () => {
  it("allows web links only", () => {
    expect(safeHref("https://example.com/a")).toBe("https://example.com/a");
    for (const bad of ["javascript:alert(1)", "data:text/html,x", "not a url", "", null]) {
      expect(safeHref(bad)).toBeUndefined();
    }
  });
});

describe("sample report", () => {
  it("has a score that matches its claims", () => {
    const count = (status: string) => sample.claims.filter((c) => c.status === status).length;
    expect(sample.score).toEqual({
      supported: count("supported"),
      partial: count("partial"),
      unverified: count("unverified"),
      total: sample.claims.length,
      percent: Math.floor((count("supported") * 100) / sample.claims.length),
    });
  });

  it("gives a short answer made only of fully proven key points", () => {
    expect(shortAnswer(sample as Report)).toEqual({
      points: [
        "The lock stops several threads from running Python code at the same moment.",
        "PEP 703 proposed a build of Python that runs without the lock and is still thread-safe.",
      ],
      message: null,
    });
  });
});

describe("shortAnswer", () => {
  const base: Report = {
    question: "Test?",
    title: "Test",
    claims: [],
    score: { supported: 0, partial: 0, unverified: 0, total: 0, percent: null },
    sources: [],
    notes: [],
  };
  const claim = (text: string, status: Status, key?: boolean): Claim => ({
    text, heading: "H", status, reason: "", quote: status === "unverified" ? null : "q",
    source_url: status === "unverified" ? null : "https://a.test", source_title: "A", snippet_only: false, key,
  });

  it("returns at most two fully proven key points, in report order", () => {
    const report = { ...base, claims: [
      claim("First", "supported", true),
      claim("Not key", "supported", false),
      claim("Second", "supported", true),
      claim("Third", "supported", true),
    ] };
    expect(shortAnswer(report)).toEqual({ points: ["First", "Second"], message: null });
  });

  it("never uses partly proven or unproven points, even if marked key", () => {
    const report = { ...base, claims: [claim("Partly", "partial", true), claim("None", "unverified", true)] };
    expect(shortAnswer(report)).toEqual({ points: [], message: NO_PROVEN_ANSWER });
  });

  it("says there is no single answer when no point is key but some have proof", () => {
    const report = { ...base, claims: [claim("Proven", "supported"), claim("Partly", "partial")] };
    expect(shortAnswer(report)).toEqual({ points: [], message: NO_SINGLE_ANSWER });
  });

  it("says there is no single answer when key points lack proof but other points have it", () => {
    const report = { ...base, claims: [claim("Key, partly", "partial", true), claim("Proven", "supported", false)] };
    expect(shortAnswer(report)).toEqual({ points: [], message: NO_SINGLE_ANSWER });
  });

  it("says no proven answer when no point has proof", () => {
    const report = { ...base, claims: [claim("Partly", "partial"), claim("None", "unverified")] };
    expect(shortAnswer(report)).toEqual({ points: [], message: NO_PROVEN_ANSWER });
  });

  it("says no proven answer when there are no points at all", () => {
    expect(shortAnswer(base)).toEqual({ points: [], message: NO_PROVEN_ANSWER });
  });
});
