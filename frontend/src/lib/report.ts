import type { Report } from "./types";

export const NO_PROVEN_ANSWER = "We could not find a proven answer.";
export const NO_SINGLE_ANSWER = "No single short answer. See the proven points below.";

export interface ShortAnswer {
  /** Up to 2 key points that have full proof. */
  points: string[];
  /** Shown instead of points when there are none. */
  message: string | null;
}

/**
 * The only place that decides what the short answer shows.
 * A point qualifies only if the writer marked it as key AND it has full proof.
 * Partly proven and unproven points never qualify.
 */
export function shortAnswer(report: Report): ShortAnswer {
  const points = report.claims
    .filter((claim) => claim.key === true && claim.status === "supported")
    .slice(0, 2)
    .map((claim) => claim.text);
  if (points.length > 0) return { points, message: null };
  const anyProof = report.claims.some((claim) => claim.status === "supported");
  return { points: [], message: anyProof ? NO_SINGLE_ANSWER : NO_PROVEN_ANSWER };
}
