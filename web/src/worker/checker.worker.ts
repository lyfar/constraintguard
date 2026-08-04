/// <reference lib="webworker" />
import init, { analyze, import_lammps_fixture, import_openmm } from "@constraintguard/wasm";
import type { WorkerRequest, WorkerResponse } from "./protocol";

/*
  Checker worker. Exact mathematics lives in the Rust core and reaches this
  worker through the local wasm-pack package. No geometry is implemented here.
*/

type CheckFn = (graphJson: string, runId: string, createdAt: string) => string;
interface WasmFunctions {
  check: CheckFn;
  importOpenMM: typeof import_openmm;
  importLammps: typeof import_lammps_fixture;
}
let wasmFunctions: Promise<WasmFunctions> | undefined;

async function loadWasm(): Promise<WasmFunctions> {
  wasmFunctions ??= init().then(() => ({
    check: analyze,
    importOpenMM: import_openmm,
    importLammps: import_lammps_fixture,
  }));
  return wasmFunctions;
}

function post(msg: WorkerResponse): void {
  (self as unknown as Worker).postMessage(msg);
}

self.onmessage = async (ev: MessageEvent<WorkerRequest>) => {
  const req = ev.data;
  if (!req) return;

  if (req.type === "check" && req.forceFail) {
    post({ type: "error", reason: "Forced worker failure (QA)" });
    return;
  }

  const started = performance.now();
  let wasm: WasmFunctions;
  try {
    wasm = await loadWasm();
  } catch (err) {
    post({
      type: "wasm_unavailable",
      reason: err instanceof Error ? err.message : String(err),
    });
    return;
  }

  try {
    if (req.type === "check") {
      const raw = JSON.parse(wasm.check(JSON.stringify(req.graph), req.runId, req.createdAt));
      post({ type: "result", raw, elapsedMs: performance.now() - started });
      return;
    }
    if (req.type === "import_openmm") {
      const raw = JSON.parse(
        wasm.importOpenMM(req.systemXml, req.pdb, req.systemName, req.pdbName, req.engineVersion),
      );
      post({ type: "imported", raw, elapsedMs: performance.now() - started });
      return;
    }
    const raw = JSON.parse(wasm.importLammps(req.payload, req.name));
    post({ type: "imported", raw, elapsedMs: performance.now() - started });
  } catch (err) {
    const reason = err instanceof Error ? err.message : String(err);
    post(req.type === "check" ? { type: "error", reason } : { type: "import_error", reason });
  }
};
