import { SealCheckIcon, ShieldWarningIcon } from "@phosphor-icons/react";
import { useMemo, useState } from "react";
import { FindingCard } from "@/components/FindingCard";
import { ModelInspector } from "@/components/ModelInspector";
import { ProvenanceFooter, StoredReferenceBanner } from "@/components/Notices";
import { SummaryBar } from "@/components/SummaryBar";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody } from "@/components/ui/panel";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ViewerPanel } from "@/components/ViewerPanel";
import type { ResultSource } from "@/hooks/useConstraintGuard";
import type { DiagnosticResult } from "@/lib/diagnostic-schema";

export function DiagnosticReport({
  result,
  source,
  elapsedMs,
}: {
  result: DiagnosticResult;
  source: ResultSource;
  elapsedMs?: number;
}) {
  const { findings, model } = result;
  const coverage = result.summary.coverage;
  const noApplicableChecks =
    result.summary.finding_count === 0 &&
    coverage.exact_complete_triangles_examined === 0 &&
    coverage.openmm_bounded_hinge_components_recognized === 0;
  const [selectedId, setSelectedId] = useState<string | null>(findings[0]?.id ?? null);
  const [showLargeModel, setShowLargeModel] = useState(false);
  const largeModel = model.atoms.length + model.constraints.length > 2_000;

  const selected = useMemo(
    () => findings.find((f) => f.id === selectedId) ?? findings[0] ?? null,
    [findings, selectedId],
  );

  // The 3D highlight follows the selected finding; the tables flag the union of
  // everything the checker reported so nothing flagged is ever hidden.
  const highlightAtomIds = selected?.atom_ids ?? [];
  const highlightConstraintIds = selected?.constraint_ids ?? [];
  const allBadAtoms = useMemo(() => new Set(findings.flatMap((f) => f.atom_ids)), [findings]);
  const allBadConstraints = useMemo(
    () => new Set(findings.flatMap((f) => f.constraint_ids)),
    [findings],
  );

  return (
    <div className="space-y-6">
      <Panel>
        <PanelBody>
          <SummaryBar result={result} elapsedMs={elapsedMs} />
        </PanelBody>
      </Panel>

      {source === "stored-reference" && <StoredReferenceBanner />}

      <div className="grid gap-6 lg:grid-cols-[1.05fr_0.95fr]">
        <div className="space-y-6">
          {largeModel && !showLargeModel ? (
            <Panel>
              <PanelBody className="space-y-3 py-8">
                <div>
                  <p className="font-medium text-ink">Full model view paused</p>
                  <p className="mt-1 text-[13px] text-ink-muted">
                    This report contains {model.atoms.length.toLocaleString()} atoms and{" "}
                    {model.constraints.length.toLocaleString()} constraints. Rendering the complete
                    model adds no evidence to the summary and can stall WebGL.
                  </p>
                </div>
                <Button variant="subtle" onClick={() => setShowLargeModel(true)}>
                  Render full model
                </Button>
              </PanelBody>
            </Panel>
          ) : (
            <>
              <ViewerPanel
                atoms={model.atoms}
                constraints={model.constraints}
                highlightAtomIds={highlightAtomIds}
                highlightConstraintIds={highlightConstraintIds}
              />
              <Panel>
                <PanelBody>
                  <Tabs defaultValue="model">
                    <TabsList className="mb-4">
                      <TabsTrigger value="model">Model</TabsTrigger>
                      <TabsTrigger value="raw">Raw JSON</TabsTrigger>
                    </TabsList>
                    <TabsContent value="model">
                      <ModelInspector
                        atoms={model.atoms}
                        constraints={model.constraints}
                        badAtomIds={allBadAtoms}
                        badConstraintIds={allBadConstraints}
                      />
                    </TabsContent>
                    <TabsContent value="raw">
                      <pre className="max-h-96 overflow-auto rounded-sm border border-border bg-bg-sunken p-3 font-mono text-[11.5px] leading-relaxed text-ink-muted">
                        {JSON.stringify(result, null, 2)}
                      </pre>
                    </TabsContent>
                  </Tabs>
                </PanelBody>
              </Panel>
            </>
          )}
        </div>

        <section aria-label="Findings" className="space-y-4">
          <div className="flex items-baseline justify-between">
            <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
              Findings · {findings.length}
            </h2>
            {findings.length > 0 && (
              <p className="font-mono text-[11px] text-ink-faint">select to focus in 3D</p>
            )}
          </div>

          {findings.length === 0 ? (
            <Panel>
              <PanelBody className="flex items-center gap-3 py-8">
                {noApplicableChecks ? (
                  <ShieldWarningIcon weight="fill" className="size-6 text-sev-info" aria-hidden />
                ) : (
                  <SealCheckIcon weight="fill" className="size-6 text-sev-ok" aria-hidden />
                )}
                <div>
                  <p className="font-medium text-ink">
                    {noApplicableChecks ? "No applicable checks" : "No covered violation found"}
                  </p>
                  {noApplicableChecks ? (
                    <p className="text-[13px] text-ink-muted">
                      No implemented check applied to this input. The checker found 0 complete
                      constraint triangles and 0 supported hinge patterns. This result does not test
                      triangle consistency, solver stability, force-field validity, or biological
                      safety.
                    </p>
                  ) : (
                    <p className="text-[13px] text-ink-muted">
                      Examined {coverage.exact_complete_triangles_examined} complete constraint
                      triangles. Recognized {coverage.openmm_bounded_hinge_components_recognized}{" "}
                      bounded OpenMM hinge components; {coverage.openmm_hinge_static_warnings}{" "}
                      produced a static/not-evaluated warning. This browser build does not run the
                      optional pinned numerical screen. This is not a full-system, solver,
                      force-field, or biological safety result.
                    </p>
                  )}
                </div>
              </PanelBody>
            </Panel>
          ) : (
            findings.map((finding, i) => (
              <FindingCard
                key={finding.id}
                finding={finding}
                atoms={model.atoms}
                index={i}
                selected={selected?.id === finding.id}
                onSelect={() => setSelectedId(finding.id)}
              />
            ))
          )}
        </section>
      </div>

      <ProvenanceFooter result={result} />
    </div>
  );
}
