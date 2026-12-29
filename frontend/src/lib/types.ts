export type Status = "supported" | "partial" | "unverified";

export interface Claim {
  text: string;
  heading: string;
  status: Status;
  reason: string;
  quote: string | null;
  source_url: string | null;
  source_title: string | null;
  snippet_only: boolean;
  key?: boolean;
}

export interface Report {
  question: string;
  title: string;
  claims: Claim[];
  score: { supported: number; partial: number; unverified: number; total: number; percent: number | null };
  sources: { url: string; title: string }[];
  notes: string[];
}

export type RunEvent =
  | { type: "queued"; position: number }
  | { type: "stage"; name: string; round: number }
  | { type: "result"; report: Report }
  | { type: "error"; message: string };
