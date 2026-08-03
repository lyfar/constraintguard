import { describe, expect, it } from "vitest";
import demoResult from "@/fixtures/impossible-triangle.result.json";
import { parseDiagnosticResult } from "./diagnostic-schema";

describe("parseDiagnosticResult", () => {
  it("accepts the demo reference result and preserves extra evidence fields", () => {
    const out = parseDiagnosticResult(demoResult);
    expect(out.ok).toBe(true);
    if (!out.ok) return;
    expect(out.result.summary.status).toBe("fail");
    expect(out.result.summary.coverage.exact_complete_triangles_examined).toBe(1);
    expect(out.result.findings).toHaveLength(1);
    // Extra certificate fields survive validation (looseObject on evidence).
    expect(out.result.findings[0].evidence.gram_determinant).toBe(-11.25);
  });

  it("rejects a payload missing required top-level fields", () => {
    const out = parseDiagnosticResult({
      schema_version: "constraintguard-diagnostic-v0",
      run_id: "x",
    });
    expect(out.ok).toBe(false);
    if (out.ok) return;
    expect(out.error).toMatch(/:/);
  });

  it("rejects a wrong schema version", () => {
    const bad = { ...(demoResult as object), schema_version: "constraintguard-diagnostic-v9" };
    expect(parseDiagnosticResult(bad).ok).toBe(false);
  });

  it("rejects an automatic remediation (repairs are never auto-applied)", () => {
    const clone = structuredClone(demoResult) as {
      findings: { remediation: { automatic: boolean } }[];
    };
    clone.findings[0].remediation.automatic = true;
    expect(parseDiagnosticResult(clone).ok).toBe(false);
  });

  it("rejects a result without bounded coverage counts", () => {
    const clone = structuredClone(demoResult) as {
      summary: Record<string, unknown>;
    };
    delete clone.summary.coverage;
    expect(parseDiagnosticResult(clone).ok).toBe(false);
  });

  it("rejects contradictory OpenMM hinge coverage", () => {
    const clone = structuredClone(demoResult);
    clone.summary.coverage.openmm_bounded_hinge_components_recognized = 1;
    expect(parseDiagnosticResult(clone).ok).toBe(false);
  });

  it("accepts a neutral OpenMM hinge review finding", () => {
    const clone = structuredClone(demoResult);
    clone.findings[0].kind = "openmm_hinge_review";
    expect(parseDiagnosticResult(clone).ok).toBe(true);
  });
});
