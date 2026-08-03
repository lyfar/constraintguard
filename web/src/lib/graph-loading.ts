import { type ConstraintGraph, constraintGraphSchema } from "./constraint-graph";
import type { Atom, Constraint } from "./diagnostic-schema";

export type GraphParseOutcome = { ok: true; graph: ConstraintGraph } | { ok: false; error: string };

export function parseGraphValue(json: unknown): GraphParseOutcome {
  const parsed = constraintGraphSchema.safeParse(json);
  if (parsed.success) return { ok: true, graph: parsed.data };
  const first = parsed.error.issues[0];
  const path = first?.path.join(".") || "(root)";
  return {
    ok: false,
    error: `${path}: ${first?.message ?? "does not match constraintguard-graph-v0"}`,
  };
}

/**
 * Parse raw JSON text into a validated constraint graph. Two failure classes are
 * reported distinctly: JSON that will not parse, and JSON that parses but does
 * not satisfy `constraintguard-graph-v0`. No type assertions are used — the
 * value is only trusted after `safeParse` succeeds.
 */
export function parseGraphText(text: string): GraphParseOutcome {
  let json: unknown;
  try {
    json = JSON.parse(text);
  } catch (err) {
    return {
      ok: false,
      error: `Not valid JSON: ${err instanceof Error ? err.message : String(err)}`,
    };
  }
  return parseGraphValue(json);
}

/**
 * Project a validated graph onto the diagnostic result's `model` shape purely for
 * rendering (atoms/constraints/3D) when no diagnostic has been computed. This is
 * unit/string coercion of values the graph already carries — never a geometry
 * computation. Atoms without positions are laid out on a line so the viewer has
 * something deterministic to draw.
 */
export function graphToModel(graph: ConstraintGraph): { atoms: Atom[]; constraints: Constraint[] } {
  const atoms: Atom[] = graph.atoms.map((a, i) => ({
    id: a.id,
    element: a.element,
    ...(a.label !== undefined ? { label: a.label } : {}),
    position: a.position_nm ?? [i, 0, 0],
  }));
  const constraints: Constraint[] = graph.constraints.map((c) => ({
    id: c.id,
    atom_ids: [c.atom_ids[0], c.atom_ids[1]],
    target_distance: Number(c.normalized_nm),
    unit: "nm",
  }));
  return { atoms, constraints };
}
