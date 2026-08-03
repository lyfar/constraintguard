import type { ConstraintGraph } from "./constraint-graph";
import type { DiagnosticResult } from "./diagnostic-schema";

export type CheckerSource = "wasm" | "stored-reference" | "none";

export interface ReproBundle {
  schema_version: "constraintguard-repro-v0";
  generated_at: string;
  tool: { name: string; ui_version: string };
  checker: { source: CheckerSource; note: string };
  input_graph: ConstraintGraph;
  diagnostic_result: DiagnosticResult | null;
}

export const UI_VERSION = "0.1.0";

const CHECKER_NOTES: Record<CheckerSource, string> = {
  wasm: "Computed in-browser by the Rust/WASM checker in a Web Worker.",
  "stored-reference": "Explicitly loaded from a stored demo result; not computed in this run.",
  none: "No diagnostic was computed; the graph was validated and rendered only.",
};

/**
 * Build a small, self-contained reproducibility bundle: the exact input graph,
 * the diagnostic result (or null when none was computed), and provenance about
 * how the result was obtained. Timestamp is injected so the builder stays pure
 * and testable.
 */
export function buildReproBundle(
  graph: ConstraintGraph,
  result: DiagnosticResult | null,
  checkerSource: CheckerSource,
  generatedAt: string,
): ReproBundle {
  return {
    schema_version: "constraintguard-repro-v0",
    generated_at: generatedAt,
    tool: { name: "ConstraintGuard viewer", ui_version: UI_VERSION },
    checker: { source: checkerSource, note: CHECKER_NOTES[checkerSource] },
    input_graph: graph,
    diagnostic_result: result,
  };
}

export function slugify(name: string): string {
  return (
    name
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/(^-|-$)/g, "") || "graph"
  );
}

/** Trigger a client-side download of a JSON payload. No network involved. */
export function downloadJson(filename: string, payload: unknown): void {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
