import {
  type Icon,
  ProhibitIcon,
  SealCheckIcon,
  ShieldWarningIcon,
  WarningDiamondIcon,
} from "@phosphor-icons/react";
import type { FindingKind, Severity } from "./diagnostic-schema";

/*
  Accessibility rule for this product: status and severity are NEVER
  color-only. Each level carries a distinct Phosphor glyph, a text label, and
  a shape/weight affordance. A colorblind or grayscale reader still gets the
  full signal from icon + label + border weight.
*/

export type StatusLevel = "pass" | "warn" | "fail" | "not-applicable";

export interface SeverityMeta {
  label: string;
  icon: Icon;
  /** Tailwind text/fill color token */
  fg: string;
  /** Tailwind soft background token */
  soft: string;
  /** Tailwind border token */
  border: string;
  /** Short glyph rendered as a text fallback (e.g. in dense tables) */
  glyph: string;
  /** ARIA weight so borders read as severity even without color */
  rank: number;
}

export const SEVERITY: Record<Severity, SeverityMeta> = {
  error: {
    label: "Error",
    icon: ProhibitIcon,
    fg: "text-sev-error",
    soft: "bg-sev-error-soft",
    border: "border-sev-error",
    glyph: "✕",
    rank: 3,
  },
  warning: {
    label: "Warning",
    icon: WarningDiamondIcon,
    fg: "text-sev-warning",
    soft: "bg-sev-warning-soft",
    border: "border-sev-warning",
    glyph: "△",
    rank: 2,
  },
  info: {
    label: "Info",
    icon: ShieldWarningIcon,
    fg: "text-sev-info",
    soft: "bg-sev-info-soft",
    border: "border-sev-info",
    glyph: "ℹ",
    rank: 1,
  },
};

export const STATUS: Record<
  StatusLevel,
  { label: string; icon: Icon; fg: string; soft: string; glyph: string }
> = {
  fail: {
    label: "Exact failure",
    icon: ProhibitIcon,
    fg: "text-sev-error",
    soft: "bg-sev-error-soft",
    glyph: "✕",
  },
  warn: {
    label: "Warning · review required",
    icon: WarningDiamondIcon,
    fg: "text-sev-warning",
    soft: "bg-sev-warning-soft",
    glyph: "△",
  },
  pass: {
    label: "No covered violation found",
    icon: SealCheckIcon,
    fg: "text-sev-ok",
    soft: "bg-sev-ok-soft",
    glyph: "✓",
  },
  "not-applicable": {
    label: "No applicable checks",
    icon: ShieldWarningIcon,
    fg: "text-sev-info",
    soft: "bg-sev-info-soft",
    glyph: "ℹ",
  },
};

const KIND_LABELS: Record<FindingKind, string> = {
  exact_infeasibility: "Exact infeasibility",
  degeneracy: "Degeneracy",
  openmm_hinge_review: "OpenMM hinge review",
  numerical_instability: "Numerical instability",
  invalid_input: "Invalid input",
};

export function kindLabel(kind: FindingKind): string {
  return KIND_LABELS[kind] ?? kind;
}
