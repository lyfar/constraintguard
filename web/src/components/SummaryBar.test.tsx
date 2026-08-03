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
});
