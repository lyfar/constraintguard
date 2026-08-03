import { describe, expect, it } from "vitest";
import impossibleGraph from "@/fixtures/impossible-triangle.graph.json";
import { graphToModel, parseGraphText } from "./graph-loading";

describe("parseGraphText", () => {
  it("accepts a valid constraint graph", () => {
    const out = parseGraphText(JSON.stringify(impossibleGraph));
    expect(out.ok).toBe(true);
    if (!out.ok) return;
    expect(out.graph.atoms).toHaveLength(3);
    expect(out.graph.constraints[2].normalized_nm).toBe("3.0");
  });

  it("rejects text that is not JSON", () => {
    const out = parseGraphText("{ not json");
    expect(out.ok).toBe(false);
    if (out.ok) return;
    expect(out.error).toMatch(/Not valid JSON/);
  });

  it("rejects JSON that does not match constraintguard-graph-v0", () => {
    const out = parseGraphText(JSON.stringify({ schema_version: "constraintguard-graph-v0" }));
    expect(out.ok).toBe(false);
    if (out.ok) return;
    expect(out.error).toMatch(/:/);
  });

  it("rejects a wrong schema version without casting", () => {
    const bad = { ...(impossibleGraph as object), schema_version: "constraintguard-graph-v9" };
    expect(parseGraphText(JSON.stringify(bad)).ok).toBe(false);
  });

  it("rejects unknown fields instead of silently stripping them", () => {
    const bad = { ...impossibleGraph, unreviewed_policy: true };
    expect(parseGraphText(JSON.stringify(bad)).ok).toBe(false);
  });
});

describe("graphToModel", () => {
  it("projects atoms and constraints for rendering", () => {
    const out = parseGraphText(JSON.stringify(impossibleGraph));
    if (!out.ok) throw new Error("fixture invalid");
    const model = graphToModel(out.graph);
    expect(model.atoms[0].position).toEqual([0, 0, 0]);
    expect(model.constraints[2].target_distance).toBe(3);
    expect(model.constraints[2].unit).toBe("nm");
  });

  it("lays out atoms on a line when positions are absent", () => {
    const noPos = {
      schema_version: "constraintguard-graph-v0",
      source: {
        name: "n",
        format: "fixture",
        sha256: "a".repeat(64),
        engine: "e",
        engine_version: "1",
      },
      atoms: [
        { id: 0, element: "X" },
        { id: 1, element: "X" },
      ],
      constraints: [
        {
          id: "c",
          atom_ids: [0, 1],
          original_value: "1.0",
          original_unit: "nm",
          normalized_nm: "1.0",
        },
      ],
    };
    const out = parseGraphText(JSON.stringify(noPos));
    if (!out.ok) throw new Error(out.error);
    const model = graphToModel(out.graph);
    expect(model.atoms.map((a) => a.position)).toEqual([
      [0, 0, 0],
      [1, 0, 0],
    ]);
  });
});
