import { cn } from "@/lib/cn";
import type { Severity } from "@/lib/diagnostic-schema";
import { SEVERITY, STATUS, type StatusLevel } from "@/lib/severity";

/*
  Severity/status are conveyed by THREE redundant channels so no meaning is
  carried by color alone (WCAG 1.4.1): a Phosphor glyph, a text label, and a
  left border whose weight encodes rank. A grayscale reader still gets it.
*/

const BORDER_BY_RANK: Record<number, string> = {
  3: "border-l-[3px]",
  2: "border-l-2",
  1: "border-l",
};

export function SeverityTag({
  severity,
  className,
  size = "md",
}: {
  severity: Severity;
  className?: string;
  size?: "sm" | "md";
}) {
  const meta = SEVERITY[severity];
  const Icon = meta.icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-xs bg-panel pr-2 pl-1.5 font-medium",
        BORDER_BY_RANK[meta.rank],
        meta.border,
        meta.soft,
        size === "sm" ? "py-0.5 text-[11px]" : "py-1 text-xs",
        className,
      )}
    >
      <Icon
        weight="bold"
        className={cn(meta.fg, size === "sm" ? "size-3.5" : "size-4")}
        aria-hidden
      />
      <span className={cn(meta.fg, "uppercase tracking-wide")}>{meta.label}</span>
    </span>
  );
}

export function StatusPill({ status, className }: { status: StatusLevel; className?: string }) {
  const meta = STATUS[status];
  const Icon = meta.icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 rounded-sm border px-2.5 py-1 text-sm font-semibold",
        meta.soft,
        status === "fail"
          ? "border-sev-error/50"
          : status === "warn"
            ? "border-sev-warning/50"
            : status === "not-applicable"
              ? "border-sev-info/50"
              : "border-sev-ok/50",
        className,
      )}
    >
      <Icon weight="fill" className={cn(meta.fg, "size-4")} aria-hidden />
      <span className={meta.fg}>{meta.label}</span>
    </span>
  );
}
