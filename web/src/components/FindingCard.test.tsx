import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import demoResult from "@/fixtures/impossible-triangle.result.json";
import { parseDiagnosticResult } from "@/lib/diagnostic-schema";
import { FindingCard } from "./FindingCard";
import { SeverityTag } from "./SeverityTag";

const parsed = parseDiagnosticResult(demoResult);
if (!parsed.ok) throw new Error("demo fixture invalid");
const finding = parsed.result.findings[0];

describe("FindingCard", () => {
  it("renders the finding so it is understandable without raw JSON", () => {
    render(<FindingCard finding={finding} index={0} selected={false} onSelect={() => {}} />);
    expect(screen.getByText("Impossible constrained triangle")).toBeInTheDocument();
    expect(screen.getByText(/cannot occur in Euclidean space/i)).toBeInTheDocument();
    // Exact evidence surfaced without reading JSON.
    expect(screen.getByText("anchored Gram matrix is positive semidefinite")).toBeInTheDocument();
    expect(screen.getByText(/Correct at least one target distance/i)).toBeInTheDocument();
    // Repair is explicitly non-automatic.
    expect(screen.getByText(/never applied automatically/i)).toBeInTheDocument();
  });

  it("exposes severity by text, not color alone", () => {
    render(<SeverityTag severity="error" />);
    expect(screen.getByText("Error")).toBeInTheDocument();
  });

  it("fires selection for 3D focus", () => {
    const onSelect = vi.fn();
    render(<FindingCard finding={finding} index={0} selected={false} onSelect={onSelect} />);
    screen.getByRole("button", { name: /Focus .* in the 3D model/i }).click();
    expect(onSelect).toHaveBeenCalledOnce();
  });
});
