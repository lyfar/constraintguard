import degenerateGraph from "@/fixtures/degenerate-triangle.graph.json";
import degenerateResult from "@/fixtures/degenerate-triangle.result.json";
import impossibleGraph from "@/fixtures/impossible-triangle.graph.json";
import impossibleResult from "@/fixtures/impossible-triangle.result.json";
import validGraph from "@/fixtures/valid-triangle.graph.json";
import validResult from "@/fixtures/valid-triangle.result.json";
import { type ConstraintGraph, constraintGraphSchema } from "./constraint-graph";

export type DemoKind = "valid" | "degenerate" | "impossible";

export interface DemoFixture {
  id: string;
  kind: DemoKind;
  label: string;
  blurb: string;
  engine: string;
  graph: ConstraintGraph;
  /** Precomputed reference result, produced by the exact core. */
  referenceResult: unknown;
}

// Parse each bundled demo graph through the schema at module load (no casts) so
// a malformed fixture fails loudly in tests rather than rendering wrong data.
function parseGraph(raw: unknown, id: string): ConstraintGraph {
  const parsed = constraintGraphSchema.safeParse(raw);
  if (!parsed.success) {
    throw new Error(`demo fixture "${id}" is not a valid constraint graph`);
  }
  return parsed.data;
}

export const DEMO_FIXTURES: DemoFixture[] = [
  {
    id: "valid-triangle",
    kind: "valid",
    label: "Valid triangle",
    blurb: "A realizable equilateral triangle. No covered violation in one exact check.",
    engine: "OpenMM 8.5.2",
    graph: parseGraph(validGraph, "valid-triangle"),
    referenceResult: validResult,
  },
  {
    id: "degenerate-triangle",
    kind: "degenerate",
    label: "Degenerate triangle",
    blurb: "Collinear 1–2–1 distances: realizable but zero-area and rank-deficient.",
    engine: "OpenMM 8.5.2",
    graph: parseGraph(degenerateGraph, "degenerate-triangle"),
    referenceResult: degenerateResult,
  },
  {
    id: "impossible-triangle",
    kind: "impossible",
    label: "Impossible triangle",
    blurb: "Distances 1, 1, 3 cannot occur in Euclidean space. Exact infeasibility.",
    engine: "OpenMM 8.5.2",
    graph: parseGraph(impossibleGraph, "impossible-triangle"),
    referenceResult: impossibleResult,
  },
];

export function getFixture(id: string): DemoFixture | undefined {
  return DEMO_FIXTURES.find((f) => f.id === id);
}
