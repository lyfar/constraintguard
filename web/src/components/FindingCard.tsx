import { ArrowBendDownRightIcon, WrenchIcon } from "@phosphor-icons/react";
import { EvidenceTable } from "@/components/EvidenceTable";
import { SeverityTag } from "@/components/SeverityTag";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";
import type { Finding } from "@/lib/diagnostic-schema";
import { kindLabel } from "@/lib/severity";

export function FindingCard({
  finding,
  index,
  selected,
  onSelect,
}: {
  finding: Finding;
  index: number;
  selected: boolean;
  onSelect: () => void;
}) {
  const headingId = `finding-${finding.id}-title`;
  return (
    <article
      aria-labelledby={headingId}
      className={cn(
        "cg-rise rounded-md border bg-panel transition-colors",
        selected
          ? "border-accent/70 ring-1 ring-accent/30"
          : "border-border hover:border-border-strong",
      )}
      style={{ animationDelay: `${index * 60}ms` }}
    >
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={selected}
        aria-label={`Focus ${finding.title} in the 3D model`}
        className="flex w-full items-start justify-between gap-3 rounded-t-md px-4 pt-3.5 pb-3 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
      >
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <SeverityTag severity={finding.severity} size="sm" />
            <Badge tone="outline">{kindLabel(finding.kind)}</Badge>
          </div>
          <h3 id={headingId} className="text-[15px] font-semibold text-ink">
            {finding.title}
          </h3>
        </div>
        <span className="mt-0.5 shrink-0 font-mono text-[11px] text-ink-faint">{finding.id}</span>
      </button>

      <div className="space-y-4 border-t border-border/70 px-4 py-3.5">
        <p className="text-[13.5px] leading-relaxed text-ink-muted">{finding.explanation}</p>

        <div className="flex flex-wrap gap-1.5">
          {finding.atom_ids.map((id) => (
            <Badge key={`a-${id}`} tone="neutral">
              atom {id}
            </Badge>
          ))}
          {finding.constraint_ids.map((id) => (
            <Badge key={`c-${id}`} tone="accent">
              {id}
            </Badge>
          ))}
        </div>

        <section
          aria-label="Exact evidence"
          className="rounded-sm border border-border bg-bg-sunken/60 p-3"
        >
          <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
            Exact evidence
          </h4>
          <EvidenceTable finding={finding} />
        </section>

        {finding.limitations.length > 0 && (
          <section aria-label="Limitations">
            <h4 className="mb-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
              Limitations
            </h4>
            <ul className="space-y-1">
              {finding.limitations.map((lim) => (
                <li key={lim} className="flex gap-2 text-[13px] text-ink-muted">
                  <ArrowBendDownRightIcon
                    weight="bold"
                    className="mt-0.5 size-3.5 shrink-0 text-ink-faint"
                    aria-hidden
                  />
                  <span>{lim}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section
          aria-label="Suggested remediation"
          className="flex items-start gap-2.5 rounded-sm border border-accent/30 bg-accent-soft/50 p-3"
        >
          <WrenchIcon
            weight="bold"
            className="mt-0.5 size-4 shrink-0 text-accent-ink"
            aria-hidden
          />
          <div>
            <p className="text-[13.5px] text-ink">{finding.remediation.action}</p>
            <p className="mt-1 text-[12px] text-ink-faint">
              Suggested only — never applied automatically.
            </p>
          </div>
        </section>
      </div>
    </article>
  );
}
