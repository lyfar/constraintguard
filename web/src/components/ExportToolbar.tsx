import { DownloadSimpleIcon, PackageIcon } from "@phosphor-icons/react";
import { Button } from "@/components/ui/button";
import type { ConstraintGraph } from "@/lib/constraint-graph";
import type { DiagnosticResult } from "@/lib/diagnostic-schema";
import { buildReproBundle, type CheckerSource, downloadJson, slugify } from "@/lib/export";

/*
  Export the diagnostic result and a small reproducibility bundle (input graph +
  result + provenance). Downloads are generated client-side; nothing leaves the
  browser.
*/
export function ExportToolbar({
  graph,
  result,
  checkerSource,
}: {
  graph: ConstraintGraph;
  result: DiagnosticResult | null;
  checkerSource: CheckerSource;
}) {
  const base = slugify(graph.source.name);

  const exportDiagnostic = () => {
    if (result) downloadJson(`${base}.diagnostic.json`, result);
  };
  const exportBundle = () => {
    const bundle = buildReproBundle(graph, result, checkerSource, new Date().toISOString());
    downloadJson(`${base}.repro-bundle.json`, bundle);
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button
        variant="subtle"
        size="sm"
        onClick={exportDiagnostic}
        disabled={!result}
        title={
          result ? "Diagnostic JSON: result and provenance only" : "No diagnostic to export yet"
        }
      >
        <DownloadSimpleIcon weight="bold" className="size-4" aria-hidden />
        Diagnostic JSON
      </Button>
      <Button
        variant="subtle"
        size="sm"
        onClick={exportBundle}
        title="Repro bundle: input graph, diagnostic result, and checker provenance"
      >
        <PackageIcon weight="bold" className="size-4" aria-hidden />
        Repro bundle
      </Button>
    </div>
  );
}
