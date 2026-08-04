import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ModelInspector } from "./ModelInspector";

describe("ModelInspector", () => {
  it("identifies PDB labels and explains their identity format", () => {
    render(
      <ModelInspector
        atoms={[{ id: 0, element: "H", label: "A:IMP1:H1", position: [0, 0, 0] }]}
        constraints={[]}
        badAtomIds={new Set()}
        badConstraintIds={new Set()}
      />,
    );

    expect(screen.getByRole("columnheader", { name: "PDB identity" })).toBeInTheDocument();
    expect(screen.getByText(/PDB identity uses chain:residue:atom name/i)).toBeInTheDocument();
    expect(screen.getByText("A:IMP1:H1")).toBeInTheDocument();
  });
});
