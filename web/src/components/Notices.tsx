import { CpuIcon, InfoIcon } from "@phosphor-icons/react";
import type { DiagnosticResult } from "@/lib/diagnostic-schema";

/*
  Shown only after an explicit stored-result action. The banner is honest about
  provenance: the numbers came from a stored result, not a live WASM run.
*/
export function StoredReferenceBanner() {
  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-md border border-sev-info/40 bg-sev-info-soft/50 px-4 py-3"
    >
      <CpuIcon weight="bold" className="mt-0.5 size-4.5 shrink-0 text-sev-info" aria-hidden />
      <div className="text-[13px]">
        <p className="font-medium text-ink">Showing explicitly selected stored result</p>
        <p className="mt-0.5 text-ink-muted">
          This reference was produced earlier by the exact core. It was not computed from the
          current input in this run.
        </p>
      </div>
    </div>
  );
}

export function ProvenanceFooter({ result }: { result: DiagnosticResult }) {
  const { provenance } = result;
  return (
    <footer className="rounded-md border border-border bg-panel px-4 py-3.5">
      <div className="flex items-center gap-2">
        <InfoIcon weight="bold" className="size-4 text-ink-faint" aria-hidden />
        <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
          Provenance &amp; boundaries
        </h2>
      </div>
      <div className="mt-3 grid gap-4 sm:grid-cols-2">
        <div>
          <p className="mb-1 text-[12px] font-medium text-ink-muted">Mathematical sources</p>
          <ul className="space-y-1">
            {provenance.math_sources.map((m) => (
              <li key={m} className="font-mono text-[12px] text-ink-faint">
                {m}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="mb-1 text-[12px] font-medium text-ink-muted">This diagnostic does not</p>
          <ul className="space-y-1">
            {provenance.limitations.map((l) => (
              <li key={l} className="text-[12px] text-ink-faint">
                {l}
              </li>
            ))}
          </ul>
        </div>
      </div>
      <p className="mt-3 border-t border-border/60 pt-2.5 font-mono text-[11px] text-ink-faint">
        tool {provenance.tool_version} · run {result.run_id} · {result.created_at}
      </p>
    </footer>
  );
}
