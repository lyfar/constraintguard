import type { Finding } from "@/lib/diagnostic-schema";

function formatValue(v: unknown): string {
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toPrecision(6);
  if (typeof v === "boolean") return v ? "true" : "false";
  if (v && typeof v === "object") {
    const exact = v as Record<string, unknown>;
    if (typeof exact.numerator === "string" && typeof exact.denominator === "string") {
      const approximate =
        typeof exact.approximate === "number" ? ` (≈ ${exact.approximate.toPrecision(6)})` : "";
      return `${exact.numerator} / ${exact.denominator}${approximate}`;
    }
    return JSON.stringify(v);
  }
  return String(v);
}

const RESERVED = new Set(["predicate", "result"]);

/*
  Renders the finding's exact evidence. `predicate` and `result` are the
  certificate's core; any additional numeric fields the core attaches (e.g.
  gram_determinant, triangle_margin) are shown verbatim below. The UI never
  computes these — it only displays what the certificate carries.
*/
export function EvidenceTable({ finding }: { finding: Finding }) {
  const extras = Object.entries(finding.evidence).filter(([k]) => !RESERVED.has(k));
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[13px]">
      <dt className="text-ink-faint">Predicate</dt>
      <dd className="font-mono text-ink">{finding.evidence.predicate}</dd>
      <dt className="text-ink-faint">Result</dt>
      <dd className="font-mono">
        <span
          className={
            finding.evidence.result === "false" || finding.evidence.result === "fail"
              ? "text-sev-error"
              : "text-ink"
          }
        >
          {finding.evidence.result}
        </span>
      </dd>
      {extras.map(([k, v]) => (
        <div key={k} className="col-span-2 grid grid-cols-subgrid">
          <dt className="text-ink-faint">{k.replace(/_/g, " ")}</dt>
          <dd className="tnum font-mono text-ink">{formatValue(v)}</dd>
        </div>
      ))}
    </dl>
  );
}
