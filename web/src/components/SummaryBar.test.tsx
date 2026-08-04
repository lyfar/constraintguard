import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import demoResult from "@/fixtures/impossible-triangle.result.json";
import { parseDiagnosticResult } from "@/lib/diagnostic-schema";
import { SummaryBar } from "./SummaryBar";

const parsed = parseDiagnosticResult(demoResult);
if (!parsed.ok) throw new Error("demo fixture invalid");

describe("SummaryBar", () => {
  it("does not advertise a numerical screen the browser cannot run", () => {
    render(<SummaryBar result={parsed.result} />);
    expect(screen.queryByText("Numerical screens")).not.toBeInTheDocument();
  });

  it("uses a neutral status when no implemented check applied", () => {
    const result = structuredClone(parsed.result);
    result.summary.status = "pass";
    result.summary.finding_count = 0;
    result.summary.coverage.exact_complete_triangles_examined = 0;
    result.summary.coverage.openmm_bounded_hinge_components_recognized = 0;
    result.summary.coverage.openmm_hinge_numerical_screens_evaluated = 0;
    result.summary.coverage.openmm_hinge_static_warnings = 0;

    render(<SummaryBar result={result} />);

    expect(screen.getByText("No applicable checks")).toBeInTheDocument();
    expect(screen.queryByText("No covered violation found")).not.toBeInTheDocument();
  });

  it("does not hide a contradictory nonzero finding count behind the neutral state", () => {
    const result = structuredClone(parsed.result);
    result.summary.status = "pass";
    result.summary.finding_count = 1;
    result.summary.coverage.exact_complete_triangles_examined = 0;
    result.summary.coverage.openmm_bounded_hinge_components_recognized = 0;

    render(<SummaryBar result={result} />);

    expect(screen.getByText("No covered violation found")).toBeInTheDocument();
    expect(screen.queryByText("No applicable checks")).not.toBeInTheDocument();
  });
});
