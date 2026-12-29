export interface RunProgress {
  stage: string | null;
  round: number;
  position: number;
  slow: boolean;
}

const FIRST: [string, string][] = [
  ["plan", "Planning the search"],
  ["search", "Searching the web"],
  ["read", "Reading web pages"],
  ["extract", "Collecting exact quotes"],
  ["write", "Writing the points"],
  ["verify", "Checking the proof"],
];

const SECOND: [string, string][] = [
  ["search", "Searching once more"],
  ["read", "Reading more pages"],
  ["extract", "Collecting more quotes"],
  ["recheck", "Rechecking open points"],
];

function headline({ stage, round, position, slow }: RunProgress): string {
  if (position > 0) return position === 1 ? "You are next in line" : `You are number ${position} in line`;
  if (!stage) return slow ? "Waking the server. This can take about a minute." : "Connecting to the server";
  if (stage === "finalise") return "Finishing the report";
  return (round === 2 ? SECOND : FIRST).find(([id]) => id === stage)?.[1] ?? "Working";
}

/** Shows only what the backend has reported. */
export function Progress({
  question,
  progress,
  onCancel,
}: {
  question: string;
  progress: RunProgress;
  onCancel: () => void;
}) {
  const steps = progress.round === 2 ? SECOND : FIRST;
  const current = progress.stage === "finalise" ? steps.length : steps.findIndex(([id]) => id === progress.stage);

  return (
    <section className="working" aria-label="Research progress">
      <div className="working-head">
        <div>
          <p className="eyebrow">Working on your question</p>
          <h1 className="working-question">{question}</h1>
        </div>
        <button type="button" className="btn-secondary" onClick={onCancel}>
          Cancel
        </button>
      </div>

      <div className="working-card">
        <p role="status" className="progress-now">
          {headline(progress)}
        </p>
        {progress.round === 2 && (
          <p className="progress-why">Some points had no proof yet, so we are checking once more.</p>
        )}
        <ol>
          {steps.map(([id, label], i) => (
            <li key={id} data-state={i < current ? "done" : i === current ? "now" : "next"}>
              {label}
              <span className="sr-only">{i < current ? " (done)" : i === current ? " (in progress)" : ""}</span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
