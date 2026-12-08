import type { Exemple, Moteur, Niveau, StreamEvent } from "./types";

export async function getEngines(): Promise<{ moteurs: Moteur[]; defaut: string }> {
  const r = await fetch("/api/moteurs");
  if (!r.ok) throw new Error("API indisponible");
  return r.json();
}

export async function getExamples(): Promise<Exemple[]> {
  const r = await fetch("/api/exemples");
  if (!r.ok) throw new Error("API indisponible");
  return r.json();
}

export interface ReviewParams {
  code: string;
  niveau: Niveau;
  moteur: string;
  tests?: string;
}

/** Lance une revue et appelle `onEvent` à chaque événement du flux SSE. */
export async function streamReview(
  params: ReviewParams,
  onEvent: (ev: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch("/api/revue/flux", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
    signal,
  });
  if (!res.ok || !res.body) {
    let msg = `Erreur ${res.status}`;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {
      /* corps non JSON */
    }
    throw new Error(msg);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx: number;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      const line = chunk.split("\n").find((l) => l.startsWith("data:"));
      if (!line) continue;
      try {
        onEvent(JSON.parse(line.slice(5).trim()) as StreamEvent);
      } catch {
        /* fragment incomplet : ignoré */
      }
    }
  }
}
