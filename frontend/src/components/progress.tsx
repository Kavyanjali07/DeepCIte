export interface RunProgress {
  stage: string | null;
  round: number;
  position: number;
  slow: boolean;
}

const FIRST = [
  ["plan", "Plan"],
  ["search", "Search"],
  ["read", "Read pages"],
  ["extract", "Collect quotes"],
  ["write", "Write claims"],
  ["verify", "Check claims"],
];
const SECOND = [
  ["search", "Search again"],
  ["read", "Read pages"],
  ["extract", "Collect quotes"],
  ["recheck", "Recheck open claims"],
];

function headline({ stage, round, position, slow }: RunProgress): string {
  if (position > 0) return position === 1 ? "You are next in line" : `You are number ${position} in line`;
  if (!stage) return slow ? "Waking the server. This can take about a minute." : "Connecting";
  if (stage === "finalise") return "Finishing the report";
  return (round === 2 ? SECOND : FIRST).find(([id]) => id === stage)?.[1] ?? "Working";
}

/** Shows only what the server has reported. */
export function Progress({ progress }: { progress: RunProgress }) {
  const steps = progress.round === 2 ? SECOND : FIRST;
  const current = progress.stage === "finalise" ? steps.length : steps.findIndex(([id]) => id === progress.stage);
  return (
    <section className="progress" aria-label="Research progress">
      <p role="status" className="progress-now">
        {headline(progress)}
      </p>
      {progress.round === 2 && <p className="progress-why">Some claims had no support, so we are looking once more.</p>}
      <ol>
        {steps.map(([id, label], i) => (
          <li key={id} data-state={i < current ? "done" : i === current ? "now" : "next"}>
            {label}
            <span className="sr-only">{i < current ? " (done)" : i === current ? " (in progress)" : ""}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
