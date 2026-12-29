"use client";

import { useEffect, useRef, useState } from "react";

import { API_URL, runResearch } from "@/lib/api";
import sampleData from "@/lib/sample.json";
import type { Report } from "@/lib/types";

import { Progress, type RunProgress } from "./progress";
import { ReportView } from "./report-view";

const sample = sampleData as Report;
const IDLE: RunProgress = { stage: null, round: 1, position: 0, slow: false };

export function Desk() {
  const [question, setQuestion] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [progress, setProgress] = useState<RunProgress | null>(null);
  const [error, setError] = useState("");
  const run = useRef<AbortController | null>(null);
  const result = useRef<HTMLDivElement>(null);

  useEffect(() => () => run.current?.abort(), []);
  useEffect(() => {
    if (report) result.current?.focus();
  }, [report]);

  async function start(event: React.FormEvent) {
    event.preventDefault();
    if (progress) return;
    const asked = question.trim();
    if (asked.length < 3) {
      setError("Write a question between 3 and 300 characters.");
      return;
    }
    const controller = new AbortController();
    run.current = controller;
    setError("");
    setReport(null);
    setProgress(IDLE);
    const slow = setTimeout(() => setProgress((p) => p && { ...p, slow: true }), 4000);
    try {
      await runResearch(asked, controller.signal, (e) => {
        clearTimeout(slow);
        if (e.type === "queued") setProgress({ ...IDLE, position: e.position });
        if (e.type === "stage") setProgress({ ...IDLE, stage: e.name, round: e.round });
        if (e.type === "result") setReport(e.report);
      });
    } catch (e) {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Something went wrong. Try again.");
    } finally {
      clearTimeout(slow);
      setProgress(null);
    }
  }

  return (
    <>
      <section className="ask">
        <h1>
          Research where every claim is tied to an <mark>exact quote</mark>
        </h1>
        <form onSubmit={start}>
          <label htmlFor="question">Your question</label>
          <div className="ask-row">
            <input
              id="question"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              maxLength={300}
              autoComplete="off"
              placeholder="Why did the Tacoma Narrows Bridge collapse?"
              aria-describedby={error ? "ask-error" : undefined}
              aria-invalid={error ? true : undefined}
            />
            {progress ? (
              <button key="cancel" type="button" onClick={() => run.current?.abort()}>
                Cancel
              </button>
            ) : (
              <button key="ask" type="submit" disabled={!API_URL}>
                Check sources
              </button>
            )}
          </div>
        </form>
        {!API_URL && <p className="notice">Live research is not connected on this site yet. The sample below shows how it works.</p>}
        <p id="ask-error" className="error" role="alert">
          {error}
        </p>
      </section>

      {progress && <Progress progress={progress} />}
      {report && (
        <div ref={result} tabIndex={-1} className="result">
          <ReportView report={report} />
        </div>
      )}
      {!report && !progress && (
        <ReportView
          report={sample}
          label="Sample report, written by hand to show the format. The quotes are real. It is not a live run."
        />
      )}
    </>
  );
}
