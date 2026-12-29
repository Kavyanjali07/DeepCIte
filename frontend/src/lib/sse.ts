import type { Report, RunEvent } from "./types";

/** Turns stream text into events. Keeps any unfinished block until the rest arrives. */
export function createParser(): (chunk: string) => RunEvent[] {
  let buffer = "";
  return (chunk) => {
    buffer += chunk;
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    return blocks.flatMap((block) => {
      const event = parseBlock(block);
      return event ? [event] : [];
    });
  };
}

function parseBlock(block: string): RunEvent | null {
  let name = "";
  let data = "";
  for (const line of block.split("\n")) {
    if (line.startsWith("event: ")) name = line.slice(7);
    else if (line.startsWith("data: ")) data += line.slice(6);
  }
  if (!name || !data) return null; // heartbeat
  const value = JSON.parse(data);
  switch (name) {
    case "queued":
      return { type: "queued", position: value.position };
    case "stage":
      return { type: "stage", name: value.name, round: value.round };
    case "result":
      return { type: "result", report: value as Report };
    case "error":
      return { type: "error", message: value.message };
    default:
      return null;
  }
}

/** Only web links may be clicked. Source addresses come from the open web. */
export function safeHref(url: string | null): string | undefined {
  if (!url) return undefined;
  try {
    const { protocol } = new URL(url);
    return protocol === "https:" || protocol === "http:" ? url : undefined;
  } catch {
    return undefined;
  }
}
