import { describe, expect, it } from "vitest";

import sample from "./sample.json";
import { createParser, safeHref } from "./sse";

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
});
