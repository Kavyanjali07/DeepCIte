"use client";

import { useId, useState } from "react";

import { safeHref } from "@/lib/sse";
import type { Claim, Report, Status } from "@/lib/types";

const LABEL: Record<Status, string> = {
  supported: "Supported",
  partial: "Partly supported",
  unverified: "Unverified",
};

function StatusMark({ status }: { status: Status }) {
  return (
    <span className="status" data-status={status}>
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
        <circle cx="8" cy="8" r="6.75" fill={status === "supported" ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.5" strokeDasharray={status === "unverified" ? "2.6 2.1" : undefined} />
        {status === "supported" && <path d="m5 8.3 2.1 2.1L11.2 6" fill="none" stroke="var(--paper)" strokeWidth="1.7" />}
        {status === "partial" && <path d="M8 1.25a6.75 6.75 0 0 1 0 13.5z" fill="currentColor" />}
      </svg>
      {LABEL[status]}
    </span>
  );
}

function Evidence({ claim }: { claim: Claim }) {
  const href = safeHref(claim.source_url);
  return (
    <div className="evidence">
      <StatusMark status={claim.status} />
      {claim.quote ? (
        <blockquote cite={href}>
          <mark>{claim.quote}</mark>
        </blockquote>
      ) : (
        <p className="no-quote">No matching quote was found for this claim.</p>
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

export function ReportView({ report, label }: { report: Report; label?: string }) {
  const [selected, setSelected] = useState(0);
  const id = useId();
  const { claims, score } = report;
  const headings = [...new Set(claims.map((c) => c.heading))];

  return (
    <article className="report" aria-labelledby={`${id}-title`}>
      {label && <p className="notice">{label}</p>}
      <header className="report-head">
        <div>
          <p className="asked">{report.question}</p>
          <h2 id={`${id}-title`}>{report.title}</h2>
        </div>
        {score.percent === null ? (
          <p className="score-none">No verifiable claims</p>
        ) : (
          <div className="score">
            <p>
              <strong>{score.percent}%</strong> supported by sources
            </p>
            <p className="counts">
              {score.supported} supported, {score.partial} partly, {score.unverified} unverified
            </p>
          </div>
        )}
      </header>

      {claims.length === 0 ? (
        <p className="empty">The sources did not answer this question. Try different words or a narrower question.</p>
      ) : (
        <div className="spread">
          <div>
            {headings.map((heading) => (
              <section key={heading} className="group">
                <h3>{heading}</h3>
                <ul>
                  {claims.map((claim, i) =>
                    claim.heading === heading ? (
                      <li key={i} data-selected={i === selected}>
                        <button type="button" aria-pressed={i === selected} onClick={() => setSelected(i)}>
                          <span className="claim" data-status={claim.status}>
                            {claim.text}
                          </span>
                          <StatusMark status={claim.status} />
                        </button>
                        {i === selected && (
                          <div className="inline-evidence">
                            <Evidence claim={claim} />
                          </div>
                        )}
                      </li>
                    ) : null,
                  )}
                </ul>
              </section>
            ))}
          </div>
          <aside aria-label="Evidence for the selected claim" aria-live="polite">
            <Evidence key={selected} claim={claims[selected]} />
          </aside>
        </div>
      )}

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
        <p key={note} className="reason">
          {note}
        </p>
      ))}
    </article>
  );
}
