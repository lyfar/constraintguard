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
    render(
      <FindingCard
        finding={finding}
        atoms={parsed.result.model.atoms}
        index={0}
        selected={false}
        onSelect={() => {}}
      />,
    );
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
    render(
      <FindingCard
        finding={finding}
        atoms={parsed.result.model.atoms}
        index={0}
        selected={false}
        onSelect={onSelect}
      />,
    );
    screen.getByRole("button", { name: /Focus .* in the 3D model/i }).click();
    expect(onSelect).toHaveBeenCalledOnce();
  });

  it("shows the PDB identity for an affected atom when available", () => {
    render(
      <FindingCard
        finding={finding}
        atoms={[{ id: 0, element: "H", label: "A:IMP1:H1", position: [0, 0, 0] }]}
        index={0}
        selected={false}
        onSelect={() => {}}
      />,
    );

    expect(screen.getByText("atom 0 · A:IMP1:H1")).toBeInTheDocument();
  });

  it("gives a hinge warning a runnable CLI handoff", () => {
    render(
      <FindingCard
        finding={{ ...finding, kind: "openmm_hinge_review", severity: "warning" }}
        atoms={parsed.result.model.atoms}
        index={0}
        selected={false}
        onSelect={() => {}}
      />,
    );
    expect(screen.getByText("Run the pinned numerical screen")).toBeInTheDocument();
    expect(screen.getByText(/constraintguard check openmm SYSTEM\.xml/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /CLI instructions/i })).toHaveAttribute(
      "href",
      expect.stringContaining("docs/cli.md"),
    );
  });
});
