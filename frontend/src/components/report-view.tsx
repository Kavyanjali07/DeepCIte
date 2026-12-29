"use client";

import { useId, useState } from "react";

import { shortAnswer } from "@/lib/report";
import { safeHref } from "@/lib/sse";
import type { Claim, Report, Status } from "@/lib/types";

const LABEL: Record<Status, string> = {
  supported: "Proof found",
  partial: "Partly proven",
  unverified: "No proof found",
};

function StatusMark({ status }: { status: Status }) {
  return (
    <span className="status" data-status={status}>
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
        <circle
          cx="8"
          cy="8"
          r="6.75"
          fill={status === "supported" ? "currentColor" : "none"}
          stroke="currentColor"
          strokeWidth="1.5"
          strokeDasharray={status === "unverified" ? "2.6 2.1" : undefined}
        />
        {status === "supported" && <path d="m5 8.3 2.1 2.1L11.2 6" fill="none" stroke="var(--paper)" strokeWidth="1.7" />}
        {status === "partial" && <path d="M8 1.25a6.75 6.75 0 0 1 0 13.5z" fill="currentColor" />}
      </svg>
      {LABEL[status]}
    </span>
  );
}

function ProofPanel({ claim }: { claim: Claim }) {
  const href = safeHref(claim.source_url);
  return (
    <div className="proof-box">
      {claim.quote ? (
        <blockquote cite={href}>
          <mark>{claim.quote}</mark>
        </blockquote>
      ) : (
        <p className="no-quote">No matching quote was found for this point.</p>
      )}
      {claim.reason && <p className="reason">{claim.reason}</p>}
      {claim.quote && (
        <p className="source">
          {href ? (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {claim.source_title || href}
            </a>
          ) : (
            claim.source_title
          )}
          {claim.snippet_only && <span className="snippet">Snippet only: the full page could not be read</span>}
        </p>
      )}
    </div>
  );
}

export function ReportView({
  report,
  label,
  backLabel,
  onBack,
}: {
  report: Report;
  label?: string;
  backLabel: string;
  onBack: () => void;
}) {
  const [open, setOpen] = useState<Record<number, boolean>>({});
  const id = useId();
  const { claims, score } = report;
  const headings = [...new Set(claims.map((c) => c.heading))];
  const answer = shortAnswer(report);

  function toggle(index: number) {
    setOpen((prev) => ({ ...prev, [index]: !prev[index] }));
  }

  return (
    <article className="report" aria-labelledby={`${id}-question`}>
      {label && <p className="demo-banner">{label}</p>}

      {/* 1. Question and Back / New question button */}
      <header className="report-head">
        <div>
          <p className="eyebrow">Question</p>
          <h1 id={`${id}-question`} className="report-question">
            {report.question}
          </h1>
        </div>
        <button type="button" className="btn-secondary" onClick={onBack}>
          {backLabel}
        </button>
      </header>

      {/* 2. Short answer (only fully supported key points, max 2) */}
      <section className="short-answer" aria-labelledby={`${id}-short`}>
        <h2 id={`${id}-short`}>Short answer</h2>
        {answer.points.length > 0 ? (
          <ul>
            {answer.points.map((point, i) => (
              <li key={i}>{point}</li>
            ))}
          </ul>
        ) : (
          <p className="short-none">{answer.message}</p>
        )}
      </section>

      {/* 3. Proof count (no percentage) */}
      <p className="proof-count">
        <strong>
          {score.supported} of {score.total}
        </strong>{" "}
        {score.total === 1 ? "point has proof" : "points have proof"}
      </p>

      {/* 4. The points, with Show proof expanding directly underneath */}
      {claims.length === 0 ? (
        <p className="empty">The sources did not answer this question. Try different words or a narrower question.</p>
      ) : (
        <div className="points">
          {headings.map((heading) => (
            <section key={heading} className="group">
              <h3>{heading}</h3>
              <ul>
                {claims.map((claim, i) =>
                  claim.heading === heading ? (
                    <li key={i} className="point-item" data-open={Boolean(open[i])}>
                      <div className="point-top">
                        <div className="point-copy">
                          <StatusMark status={claim.status} />
                          <p className="claim" data-status={claim.status}>
                            {claim.text}
                          </p>
                        </div>
                        <button
                          type="button"
                          className="proof-toggle"
                          aria-expanded={Boolean(open[i])}
                          aria-controls={`${id}-proof-${i}`}
                          onClick={() => toggle(i)}
                        >
                          {open[i] ? "Hide proof" : "Show proof"}
                        </button>
                      </div>
                      {open[i] && (
                        <div id={`${id}-proof-${i}`} className="point-proof">
                          <ProofPanel claim={claim} />
                        </div>
                      )}
                    </li>
                  ) : null,
                )}
              </ul>
            </section>
          ))}
        </div>
      )}

      {/* 5. The pages read */}
      {report.sources.length > 0 && (
        <section className="sources">
          <h3>Pages read</h3>
          <ul>
            {report.sources.map((s) => (
              <li key={s.url}>
                <a href={safeHref(s.url)} target="_blank" rel="noopener noreferrer">
                  {s.title}
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}

      {report.notes.map((note) => (
        <p key={note} className="reason note-line">
          {note}
        </p>
      ))}
    </article>
  );
}
