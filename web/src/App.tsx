import { ArrowCounterClockwiseIcon } from "@phosphor-icons/react";
import { useCallback, useMemo, useState } from "react";
import { DiagnosticHeader } from "@/components/DiagnosticHeader";
import { DiagnosticReport } from "@/components/DiagnosticReport";
import { DropOverlay, useFileDrop } from "@/components/DropOverlay";
import { ExportToolbar } from "@/components/ExportToolbar";
import {
  DemoSelector,
  FileButton,
  LammpsFileButton,
  OpenMMFileButton,
} from "@/components/SourceControls";
import { SourceLoader } from "@/components/SourceLoader";
import { InvalidInputState, LoadingState, WorkerErrorState } from "@/components/StateScreens";
import { Button } from "@/components/ui/button";
import { TooltipProvider } from "@/components/ui/tooltip";
import { type Scenario, scenarioFromSearch, useConstraintGuard } from "@/hooks/useConstraintGuard";
import type { CheckerSource } from "@/lib/export";

export function App() {
  const scenario = useMemo<Scenario>(() => scenarioFromSearch(window.location.search), []);
  const { state, loadDemo, loadReference, loadFile, loadOpenMMFiles, loadLammpsFile, reset } =
    useConstraintGuard(scenario);
  const [dropError, setDropError] = useState<string | null>(null);

  const onGraphFile = useCallback(
    (file: File) => {
      setDropError(null);
      if (!/\.json$/i.test(file.name) && file.type !== "application/json") {
        reset();
        setDropError(`"${file.name}" is not a .json file`);
        return;
      }
      loadFile(file);
    },
    [loadFile, reset],
  );

  const onDroppedFiles = useCallback(
    (files: File[]) => {
      setDropError(null);
      if (files.some((file) => /\.(xml|pdb|ent)$/i.test(file.name))) {
        loadOpenMMFiles(files);
        return;
      }
      if (files.length !== 1) {
        reset();
        setDropError("Drop one graph/LAMMPS JSON, or one XML with at most one PDB.");
        return;
      }
      const [file] = files;
      if (!/\.json$/i.test(file.name) && file.type !== "application/json") {
        reset();
        setDropError(`"${file.name}" is not a supported XML, PDB, or JSON input`);
        return;
      }
      if (/\.constraint\.json$/i.test(file.name)) {
        loadLammpsFile(file);
      } else {
        loadFile(file);
      }
    },
    [loadFile, loadLammpsFile, loadOpenMMFiles, reset],
  );

  const { dragging, handlers } = useFileDrop(onDroppedFiles);

  const showLoaded = state.phase !== "empty";
  const checkerSource: CheckerSource =
    state.resultSource === "wasm"
      ? "wasm"
      : state.resultSource === "stored-reference"
        ? "stored-reference"
        : "none";

  return (
    <TooltipProvider delayDuration={200}>
      <div className="min-h-dvh" {...handlers}>
        <a
          href="#report"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-sm focus:border focus:border-accent focus:bg-panel focus:px-3 focus:py-2 focus:text-sm"
        >
          Skip to report
        </a>
        <DiagnosticHeader
          right={
            showLoaded ? (
              <div className="flex items-center gap-2">
                {state.phase === "ready" && state.graph && (
                  <ExportToolbar
                    graph={state.graph}
                    result={state.phase === "ready" ? (state.result ?? null) : null}
                    checkerSource={checkerSource}
                  />
                )}
                <Button variant="ghost" size="sm" onClick={reset}>
                  <ArrowCounterClockwiseIcon weight="bold" className="size-4" aria-hidden />
                  New
                </Button>
              </div>
            ) : null
          }
        />

        <main id="report" className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 sm:py-8">
          {dropError && (
            <p
              role="alert"
              className="mx-auto mb-4 max-w-2xl rounded-sm border border-sev-error/50 bg-sev-error-soft px-3 py-2 text-[13px] text-sev-error"
            >
              {dropError}
            </p>
          )}

          {state.phase === "empty" && (
            <SourceLoader
              onSelectDemo={loadDemo}
              onSelectReference={loadReference}
              onFile={onGraphFile}
              onOpenMMFiles={loadOpenMMFiles}
              onLammpsFile={loadLammpsFile}
            />
          )}
          {state.phase === "loading" && <LoadingState />}
          {state.phase === "invalid" && (
            <InvalidInputState
              detail={state.detail}
              filename={state.input?.filename}
              onBack={reset}
            />
          )}
          {state.phase === "worker-error" && (
            <WorkerErrorState detail={state.detail} onRetry={reset} />
          )}
          {state.phase === "ready" && state.result && state.resultSource && (
            <DiagnosticReport
              result={state.result}
              source={state.resultSource}
              elapsedMs={state.elapsedMs}
            />
          )}

          {showLoaded && state.phase !== "loading" && (
            <div className="mt-8 flex flex-col items-center gap-3 border-t border-border/60 pt-6">
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
                Load another
              </p>
              <div className="flex w-full max-w-3xl flex-col items-stretch gap-2 sm:flex-row">
                <DemoSelector onSelect={loadDemo} onSelectReference={loadReference} layout="row" />
                <FileButton onFile={onGraphFile} variant="subtle" />
              </div>
              <div className="flex flex-wrap justify-center gap-2">
                <OpenMMFileButton onFiles={loadOpenMMFiles} variant="subtle" />
                <LammpsFileButton onFile={loadLammpsFile} variant="subtle" />
              </div>
            </div>
          )}
        </main>

        <footer className="mx-auto max-w-[1400px] px-4 pb-10 sm:px-6">
          <p className="border-t border-border/60 pt-4 text-[11px] text-ink-faint">
            Raw files are parsed and checked in a local Web Worker and are not uploaded by this
            checker. Exact mathematics runs in the bundled Rust/WASM core, not this interface.
            OpenMM support is limited to System Particles/Constraints plus an optional single-model
            PDB; LAMMPS support is the bounded ConstraintGuard fixture, not general input scripts.
          </p>
          <p className="mt-2 text-[11px] text-ink-faint">
            Tagged source{" "}
            <a
              className="underline decoration-border underline-offset-2 hover:text-ink-muted"
              href="https://github.com/lyfar/constraintguard/tree/v0.2.3"
            >
              v0.2.3
            </a>{" "}
            is available on GitHub under Apache-2.0. Third-party licenses and notices are available
            in the{" "}
            <a
              className="underline decoration-border underline-offset-2 hover:text-ink-muted"
              href="/THIRD_PARTY_NOTICES.txt"
            >
              bundled notice file
            </a>
            .
          </p>
        </footer>

        <DropOverlay visible={dragging} />
      </div>
    </TooltipProvider>
  );
}
