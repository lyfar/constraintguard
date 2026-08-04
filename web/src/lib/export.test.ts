import { describe, expect, it } from "vitest";
import impossibleGraphJson from "@/fixtures/impossible-triangle.graph.json";
import impossibleResult from "@/fixtures/impossible-triangle.result.json";
import { parseDiagnosticResult } from "./diagnostic-schema";
import { buildReproBundle, slugify, UI_VERSION } from "./export";
import { parseGraphText } from "./graph-loading";

const graphOut = parseGraphText(JSON.stringify(impossibleGraphJson));
if (!graphOut.ok) throw new Error("graph fixture invalid");
const resOut = parseDiagnosticResult(impossibleResult);
if (!resOut.ok) throw new Error("result fixture invalid");

describe("buildReproBundle", () => {
  it("bundles the input graph, result and provenance", () => {
    const bundle = buildReproBundle(
      graphOut.graph,
      resOut.result,
      "stored-reference",
      "2026-07-28T00:00:00.000Z",
    );
    expect(bundle.schema_version).toBe("constraintguard-repro-v0");
    expect(bundle.generated_at).toBe("2026-07-28T00:00:00.000Z");
    expect(bundle.checker.source).toBe("stored-reference");
    expect(bundle.input_graph.source.name).toBe("impossible-triangle");
    expect(bundle.diagnostic_result?.summary.status).toBe("fail");
    expect(bundle.tool.ui_version).toBe("0.2.3");
    expect(UI_VERSION).toBe("0.2.3");
  });

  it("records the absence of a computed diagnostic", () => {
    const bundle = buildReproBundle(graphOut.graph, null, "none", "2026-07-28T00:00:00.000Z");
    expect(bundle.diagnostic_result).toBeNull();
    expect(bundle.checker.source).toBe("none");
    expect(bundle.checker.note).toMatch(/No diagnostic/);
  });
});

describe("slugify", () => {
  it("makes filesystem-safe slugs", () => {
    expect(slugify("Impossible Triangle #1")).toBe("impossible-triangle-1");
    expect(slugify("")).toBe("graph");
  });
});
