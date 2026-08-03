import { StatusPill } from "@/components/SeverityTag";
import { Badge } from "@/components/ui/badge";
import type { DiagnosticResult } from "@/lib/diagnostic-schema";

function Stat({ label, value, mono = true }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-[10.5px] font-medium uppercase tracking-[0.14em] text-ink-faint">
        {label}
      </dt>
      <dd className={mono ? "tnum font-mono text-[13px] text-ink" : "text-[13px] text-ink"}>
        {value}
      </dd>
    </div>
  );
}

export function SummaryBar({
  result,
  elapsedMs,
}: {
  result: DiagnosticResult;
  elapsedMs?: number;
}) {
  const { summary, source } = result;
  const scan = elapsedMs ?? summary.scan_ms;
  const coverage = summary.coverage;
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-3">
        <StatusPill status={summary.status} />
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-ink">{source.name}</h1>
          <p className="font-mono text-[12px] text-ink-faint">
            {source.engine} {source.engine_version} · {source.format}
          </p>
        </div>
      </div>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-4">
        <Stat label="Findings" value={String(summary.finding_count)} />
        <Stat label="Exact triangles" value={String(coverage.exact_complete_triangles_examined)} />
        <Stat
          label="Bounded hinges"
          value={String(coverage.openmm_bounded_hinge_components_recognized)}
        />
        <Stat label="Static warnings" value={String(coverage.openmm_hinge_static_warnings)} />
        <Stat label="Scan" value={`${scan.toFixed(scan < 10 ? 2 : 0)} ms`} />
        <Stat label="Atoms" value={String(result.model.atoms.length)} />
        <Stat label="Constraints" value={String(result.model.constraints.length)} />
      </dl>
      <div className="flex items-center gap-2">
        <Badge tone="outline" title={`SHA-256 ${source.sha256}`}>
          sha {source.sha256.slice(0, 10)}
        </Badge>
      </div>
    </div>
  );
}
