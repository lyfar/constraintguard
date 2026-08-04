import { useCallback, useEffect, useRef, useState } from "react";
import type { ConstraintGraph } from "@/lib/constraint-graph";
import { type DiagnosticResult, parseDiagnosticResult } from "@/lib/diagnostic-schema";
import { getFixture } from "@/lib/fixtures";
import { parseGraphText, parseGraphValue } from "@/lib/graph-loading";
import { IMPORT_LIMITS, oversizedFile } from "@/lib/import-limits";
import type { WorkerRequest, WorkerResponse } from "@/worker/protocol";

export type Phase = "empty" | "loading" | "ready" | "invalid" | "worker-error";
export type ResultSource = "wasm" | "stored-reference";

export interface InputMeta {
  origin: "demo" | "file" | "raw-file";
  label: string;
  filename?: string;
}

export interface CGState {
  phase: Phase;
  graph?: ConstraintGraph;
  input?: InputMeta;
  result?: DiagnosticResult;
  resultSource?: ResultSource;
  detail?: string;
  elapsedMs?: number;
}

export type Scenario = "normal" | "wasm-fail" | "malformed" | "empty" | "loading";

export function scenarioFromSearch(search: string): Scenario {
  const p = new URLSearchParams(search);
  if (p.get("state") === "empty") return "empty";
  if (p.get("state") === "loading") return "loading";
  if (p.get("state") === "malformed") return "malformed";
  if (p.get("wasm") === "fail") return "wasm-fail";
  return "normal";
}

const MALFORMED_SAMPLE = {
  schema_version: "constraintguard-diagnostic-v0",
  run_id: "broken",
  summary: { status: "fail", finding_count: 1, scan_ms: 0.2 },
};

export interface Controller {
  state: CGState;
  loadDemo: (id: string) => void;
  loadReference: (id: string) => void;
  loadText: (text: string, input: InputMeta) => void;
  loadFile: (file: File) => void;
  loadOpenMMFiles: (files: File[]) => void;
  loadLammpsFile: (file: File) => void;
  reset: () => void;
}

export function useConstraintGuard(initialScenario: Scenario = "normal"): Controller {
  const [state, setState] = useState<CGState>({ phase: "empty" });
  const workerRef = useRef<Worker | null>(null);
  const runIdRef = useRef(0);

  const teardownWorker = useCallback(() => {
    workerRef.current?.terminate();
    workerRef.current = null;
  }, []);

  const invalidatePending = useCallback(() => {
    teardownWorker();
    runIdRef.current++;
  }, [teardownWorker]);

  const runCheck = useCallback(
    (graph: ConstraintGraph, input: InputMeta, forceFail: boolean) => {
      invalidatePending();
      const runId = runIdRef.current;
      setState({ phase: "loading", graph, input });

      const worker = new Worker(new URL("../worker/checker.worker.ts", import.meta.url), {
        type: "module",
      });
      workerRef.current = worker;

      const stale = () => runId !== runIdRef.current;

      worker.onmessage = (ev: MessageEvent<WorkerResponse>) => {
        if (stale()) return;
        const msg = ev.data;
        if (msg.type === "result") {
          const parsed = parseDiagnosticResult(msg.raw);
          if (parsed.ok) {
            teardownWorker();
            setState({
              phase: "ready",
              graph,
              input,
              result: parsed.result,
              resultSource: "wasm",
              elapsedMs: msg.elapsedMs,
            });
          } else {
            invalidatePending();
            setState({
              phase: "worker-error",
              graph,
              input,
              detail: `Checker returned an invalid result — ${parsed.error}`,
            });
          }
        } else if (msg.type === "wasm_unavailable") {
          invalidatePending();
          setState({
            phase: "worker-error",
            graph,
            input,
            detail: `Bundled WASM checker unavailable: ${msg.reason}`,
          });
        } else {
          invalidatePending();
          setState({
            phase: "worker-error",
            graph,
            input,
            detail:
              msg.type === "error" || msg.type === "import_error"
                ? msg.reason
                : "Checker returned an unexpected worker message",
          });
        }
      };

      worker.onerror = (ev) => {
        if (stale()) return;
        invalidatePending();
        setState({
          phase: "worker-error",
          graph,
          input,
          detail: ev.message || "Checker worker crashed",
        });
      };

      const req: WorkerRequest = {
        type: "check",
        graph,
        runId: `browser-${crypto.randomUUID()}`,
        createdAt: new Date().toISOString(),
        forceFail,
      };
      worker.postMessage(req);
    },
    [invalidatePending, teardownWorker],
  );

  const loadDemo = useCallback(
    (id: string, forceFail = false) => {
      const demo = getFixture(id);
      if (!demo) {
        invalidatePending();
        setState({ phase: "invalid", detail: `Unknown demo "${id}"` });
        return;
      }
      runCheck(demo.graph, { origin: "demo", label: demo.label }, forceFail);
    },
    [invalidatePending, runCheck],
  );

  const loadReference = useCallback(
    (id: string) => {
      const demo = getFixture(id);
      if (!demo) {
        invalidatePending();
        setState({ phase: "invalid", detail: `Unknown stored reference "${id}"` });
        return;
      }
      const parsed = parseDiagnosticResult(demo.referenceResult);
      if (!parsed.ok) {
        invalidatePending();
        setState({ phase: "invalid", detail: `Stored reference is invalid: ${parsed.error}` });
        return;
      }
      invalidatePending();
      setState({
        phase: "ready",
        graph: demo.graph,
        input: { origin: "demo", label: `${demo.label} stored reference` },
        result: parsed.result,
        resultSource: "stored-reference",
      });
    },
    [invalidatePending],
  );

  const loadText = useCallback(
    (text: string, input: InputMeta) => {
      const outcome = parseGraphText(text);
      if (!outcome.ok) {
        invalidatePending();
        setState({ phase: "invalid", input, detail: outcome.error });
        return;
      }
      runCheck(outcome.graph, input, false);
    },
    [invalidatePending, runCheck],
  );

  const importGraph = useCallback(
    (request: WorkerRequest, input: InputMeta) => {
      invalidatePending();
      const runId = runIdRef.current;
      setState({ phase: "loading", input });
      const worker = new Worker(new URL("../worker/checker.worker.ts", import.meta.url), {
        type: "module",
      });
      workerRef.current = worker;
      const stale = () => runId !== runIdRef.current;

      worker.onmessage = (event: MessageEvent<WorkerResponse>) => {
        if (stale()) return;
        const message = event.data;
        if (message.type === "imported") {
          const parsed = parseGraphValue(message.raw);
          if (!parsed.ok) {
            invalidatePending();
            setState({
              phase: "invalid",
              input,
              detail: `Local importer returned a graph outside the v0 contract — ${parsed.error}`,
            });
            return;
          }
          runCheck(parsed.graph, input, false);
          return;
        }
        if (message.type === "import_error") {
          invalidatePending();
          setState({ phase: "invalid", input, detail: message.reason });
          return;
        }
        if (message.type === "wasm_unavailable") {
          invalidatePending();
          setState({
            phase: "worker-error",
            input,
            detail: `Bundled WASM importer unavailable: ${message.reason}`,
          });
          return;
        }
        invalidatePending();
        setState({
          phase: "worker-error",
          input,
          detail:
            message.type === "error"
              ? message.reason
              : "Local importer returned an unexpected worker message",
        });
      };
      worker.onerror = (event) => {
        if (stale()) return;
        invalidatePending();
        setState({
          phase: "worker-error",
          input,
          detail: event.message || "Importer worker crashed",
        });
      };
      worker.postMessage(request);
    },
    [invalidatePending, runCheck],
  );

  const loadFile = useCallback(
    (file: File) => {
      const input = { origin: "file" as const, label: file.name, filename: file.name };
      const sizeError = oversizedFile(file, IMPORT_LIMITS.graph, "Graph JSON");
      if (sizeError) {
        invalidatePending();
        setState({ phase: "invalid", input, detail: sizeError });
        return;
      }
      invalidatePending();
      const readId = runIdRef.current;
      setState({
        phase: "loading",
        input,
      });
      file
        .text()
        .then((text) => {
          if (readId === runIdRef.current) loadText(text, input);
        })
        .catch((err) => {
          if (readId !== runIdRef.current) return;
          invalidatePending();
          setState({
            phase: "invalid",
            input,
            detail: `Could not read file: ${err instanceof Error ? err.message : String(err)}`,
          });
        });
    },
    [invalidatePending, loadText],
  );

  const loadOpenMMFiles = useCallback(
    (files: File[]) => {
      const xmlFiles = files.filter((file) => /\.xml$/i.test(file.name));
      const pdbFiles = files.filter((file) => /\.(pdb|ent)$/i.test(file.name));
      const unknownFiles = files.filter(
        (file) => !xmlFiles.includes(file) && !pdbFiles.includes(file),
      );
      const displayName = files.map((file) => file.name).join(" + ") || "OpenMM import";
      const input = { origin: "raw-file" as const, label: displayName, filename: displayName };
      if (xmlFiles.length !== 1 || pdbFiles.length > 1 || unknownFiles.length > 0) {
        invalidatePending();
        setState({
          phase: "invalid",
          input,
          detail:
            "OpenMM import needs exactly one .xml System file and at most one .pdb or .ent coordinate file.",
        });
        return;
      }
      const xml = xmlFiles[0];
      const pdb = pdbFiles[0];
      const sizeError =
        oversizedFile(xml, IMPORT_LIMITS.openmmXml, "OpenMM System XML") ??
        (pdb ? oversizedFile(pdb, IMPORT_LIMITS.pdb, "PDB") : undefined);
      if (sizeError) {
        invalidatePending();
        setState({ phase: "invalid", input, detail: sizeError });
        return;
      }
      invalidatePending();
      const readId = runIdRef.current;
      setState({ phase: "loading", input });
      Promise.all([xml.text(), pdb?.text()])
        .then(([systemXml, pdbText]) => {
          if (readId !== runIdRef.current) return;
          importGraph(
            {
              type: "import_openmm",
              systemXml,
              ...(pdbText !== undefined ? { pdb: pdbText } : {}),
              systemName: xml.name,
              ...(pdb ? { pdbName: pdb.name } : {}),
              engineVersion: "auto",
            },
            input,
          );
        })
        .catch((error) => {
          if (readId !== runIdRef.current) return;
          invalidatePending();
          setState({
            phase: "invalid",
            input,
            detail: `Could not read OpenMM input: ${
              error instanceof Error ? error.message : String(error)
            }`,
          });
        });
    },
    [importGraph, invalidatePending],
  );

  const loadLammpsFile = useCallback(
    (file: File) => {
      const input = { origin: "raw-file" as const, label: file.name, filename: file.name };
      const sizeError = oversizedFile(file, IMPORT_LIMITS.lammps, "LAMMPS constraint fixture");
      if (sizeError) {
        invalidatePending();
        setState({ phase: "invalid", input, detail: sizeError });
        return;
      }
      invalidatePending();
      const readId = runIdRef.current;
      setState({ phase: "loading", input });
      file
        .text()
        .then((payload) => {
          if (readId === runIdRef.current) {
            importGraph({ type: "import_lammps", payload, name: file.name }, input);
          }
        })
        .catch((error) => {
          if (readId !== runIdRef.current) return;
          invalidatePending();
          setState({
            phase: "invalid",
            input,
            detail: `Could not read LAMMPS fixture: ${
              error instanceof Error ? error.message : String(error)
            }`,
          });
        });
    },
    [importGraph, invalidatePending],
  );

  const reset = useCallback(() => {
    invalidatePending();
    setState({ phase: "empty" });
  }, [invalidatePending]);

  // One-time bootstrap for QA scenarios / deep-linked demos.
  // biome-ignore lint/correctness/useExhaustiveDependencies: run once on mount
  useEffect(() => {
    if (initialScenario === "empty") {
      setState({ phase: "empty" });
    } else if (initialScenario === "loading") {
      setState({ phase: "loading", input: { origin: "demo", label: "…" } });
    } else if (initialScenario === "malformed") {
      const parsed = parseDiagnosticResult(MALFORMED_SAMPLE);
      setState({
        phase: parsed.ok ? "ready" : "invalid",
        detail: parsed.ok ? undefined : parsed.error,
      });
    } else if (initialScenario === "wasm-fail") {
      loadDemo("impossible-triangle", true);
    }
    return () => invalidatePending();
  }, []);

  return {
    state,
    loadDemo,
    loadReference,
    loadText,
    loadFile,
    loadOpenMMFiles,
    loadLammpsFile,
    reset,
  };
}
