"use client";

import { useEffect, useRef, useState } from "react";

import { API_URL, runResearch } from "@/lib/api";
import sampleData from "@/lib/sample.json";
import type { Report } from "@/lib/types";

import { HeroGraphic } from "./hero-graphic";
import { Progress, type RunProgress } from "./progress";
import { ReportView } from "./report-view";

const sample = sampleData as Report;
const IDLE: RunProgress = { stage: null, round: 1, position: 0, slow: false };

export function Desk() {
  const [question, setQuestion] = useState("");
  const [activeQuestion, setActiveQuestion] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [showingExample, setShowingExample] = useState(false);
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
    if (progress || !API_URL) return;
    const asked = question.trim();
    if (asked.length < 3) {
      setError("Write a question between 3 and 300 characters.");
      return;
    }
    const controller = new AbortController();
    run.current = controller;
    setError("");
    setReport(null);
    setShowingExample(false);
    setActiveQuestion(asked);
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

  function openExample() {
    setError("");
    setShowingExample(true);
    setReport(sample);
  }

  function goBack() {
    setReport(null);
    setShowingExample(false);
    setError("");
  }

  if (progress) {
    return <Progress question={activeQuestion} progress={progress} onCancel={() => run.current?.abort()} />;
  }

  if (report) {
    return (
      <div ref={result} tabIndex={-1} className="result">
        <ReportView
          report={report}
          label={
            showingExample
              ? "Example report, written by hand with real quotes. It is not a live run."
              : undefined
          }
          backLabel={showingExample ? "Back" : "New question"}
          onBack={goBack}
        />
      </div>
    );
  }

  return (
    <section className="ask">
      <h1>Ask a question. See the proof.</h1>
      <p className="lead">
        DeepCite searches the web, answers your question, and shows the exact sentence behind each point.
      </p>

      <HeroGraphic />

      {API_URL ? (
        <form onSubmit={start} className="ask-form">
          <label htmlFor="question">Your question</label>
          <div className="ask-row">
            <input
              id="question"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              maxLength={300}
              autoComplete="off"
              placeholder="Why did the Tacoma bridge fall?"
              aria-describedby={error ? "ask-error" : undefined}
              aria-invalid={error ? true : undefined}
            />
            <button type="submit" className="btn-primary">
              Find the answer
            </button>
          </div>
        </form>
      ) : (
        <div className="demo-box">
          <p className="demo-title">This is a demo</p>
          <button type="button" className="btn-primary" onClick={openExample}>
            See an example
          </button>
        </div>
      )}

      <p id="ask-error" className="error" role="alert">
        {error}
      </p>
    </section>
  );
}
