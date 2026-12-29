import { createParser } from "./sse";
import type { RunEvent } from "./types";

const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim().replace(/\/+$/, "");

/** Undefined on a deployed site that has no backend address yet. */
export const API_URL =
  configured || (process.env.NODE_ENV === "production" ? undefined : "http://localhost:8000");

const SILENCE_LIMIT_MS = 90_000;

function waitText(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return "later";
  if (seconds < 90) return "in about a minute";
  if (seconds < 5400) return `in about ${Math.ceil(seconds / 60)} minutes`;
  return `in about ${Math.ceil(seconds / 3600)} hours`;
}

async function explain(response: Response): Promise<string> {
  const body = await response.json().catch(() => null);
  const detail = typeof body?.detail === "string" ? body.detail : "";
  if (response.status === 422) return "Write a question between 3 and 300 characters.";
  if (response.status === 429 || (response.status === 503 && response.headers.has("Retry-After"))) {
    return `${detail || "The service is busy."} You can ask again ${waitText(Number(response.headers.get("Retry-After")))}.`;
  }
  return detail || `The server could not start the research (error ${response.status}).`;
}

/** Runs one question. Throws an Error with a message that can be shown as it is. */
export async function runResearch(
  question: string,
  signal: AbortSignal,
  onEvent: (event: RunEvent) => void,
): Promise<void> {
  if (!API_URL) throw new Error("Live research is not connected on this site yet.");

  const silence = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const heard = () => {
    clearTimeout(timer);
    timer = setTimeout(() => silence.abort(), SILENCE_LIMIT_MS);
  };
  heard();

  let finished = false;
  try {
    const response = await fetch(`${API_URL}/api/research/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal: AbortSignal.any([signal, silence.signal]),
    });
    if (!response.ok || !response.body) throw new Error(await explain(response));

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    const parse = createParser();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      heard();
      for (const event of parse(decoder.decode(value, { stream: true }))) {
        if (event.type === "error") throw new Error(event.message);
        if (event.type === "result") finished = true;
        onEvent(event);
      }
    }
  } catch (error) {
    if (signal.aborted) throw error;
    if (silence.signal.aborted) throw new Error("The server stopped responding. Try again in a minute.");
    if (error instanceof TypeError) throw new Error("Could not reach the server. Check your connection and try again.");
    throw error;
  } finally {
    clearTimeout(timer);
  }
  if (!finished) throw new Error("The connection closed before the report was ready. Try again.");
}
