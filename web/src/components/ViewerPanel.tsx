import { CubeIcon } from "@phosphor-icons/react";
import { lazy, Suspense, useEffect, useState } from "react";
import { Panel, PanelHeader, PanelTitle } from "@/components/ui/panel";
import { Skeleton } from "@/components/ui/skeleton";
import type { Atom, Constraint } from "@/lib/diagnostic-schema";

// Lazy so the WebGL bundle (3Dmol) is only fetched when a report is shown.
const MoleculeViewer = lazy(() => import("@/components/MoleculeViewer"));

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(() =>
    typeof window !== "undefined"
      ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
      : false,
  );
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const on = () => setReduced(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return reduced;
}

export function ViewerPanel({
  atoms,
  constraints,
  highlightAtomIds,
  highlightConstraintIds,
}: {
  atoms: Atom[];
  constraints: Constraint[];
  highlightAtomIds: number[];
  highlightConstraintIds: string[];
}) {
  const reducedMotion = usePrefersReducedMotion();
  return (
    <Panel className="flex flex-col overflow-hidden">
      <PanelHeader>
        <div className="flex items-center gap-2">
          <CubeIcon weight="bold" className="size-4 text-ink-faint" aria-hidden />
          <PanelTitle>3D model</PanelTitle>
        </div>
        <dl className="flex items-center gap-4 text-[11px]">
          <div className="flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-full bg-sev-error ring-2 ring-sev-error/30"
              aria-hidden
            />
            <dt className="text-ink-muted">Flagged cluster</dt>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="size-2.5 rounded-full bg-ink-faint/70" aria-hidden />
            <dt className="text-ink-muted">Other atoms</dt>
          </div>
        </dl>
      </PanelHeader>
      <div className="relative min-h-[340px] flex-1 bg-bg-sunken lg:min-h-[440px]">
        <Suspense
          fallback={
            <div className="absolute inset-0 flex items-center justify-center">
              <Skeleton className="h-[85%] w-[90%]" />
              <span className="sr-only">Loading 3D viewer…</span>
            </div>
          }
        >
          <MoleculeViewer
            atoms={atoms}
            constraints={constraints}
            highlightAtomIds={highlightAtomIds}
            highlightConstraintIds={highlightConstraintIds}
            reducedMotion={reducedMotion}
          />
        </Suspense>
      </div>
      <p className="border-t border-border px-4 py-2 text-[11px] text-ink-faint">
        Drag to rotate · scroll to zoom. The flagged cluster is drawn larger with dashed bonds so it
        reads without relying on color.
      </p>
    </Panel>
  );
}
