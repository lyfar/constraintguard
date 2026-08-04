import type { ConstraintGraph } from "@/lib/constraint-graph";

/** Messages the app sends into the checker worker. */
export type WorkerRequest =
  | {
      type: "check";
      graph: ConstraintGraph;
      runId: string;
      createdAt: string;
      /** QA hook: force a hard worker failure to exercise the error state. */
      forceFail?: boolean;
    }
  | {
      type: "import_openmm";
      systemXml: string;
      pdb?: string;
      systemName: string;
      pdbName?: string;
      engineVersion: string;
    }
  | {
      type: "import_lammps";
      payload: string;
      name: string;
    };

/** Messages the worker sends back. */
export type WorkerResponse =
  | { type: "result"; raw: unknown; elapsedMs: number }
  | { type: "imported"; raw: unknown; elapsedMs: number }
  | { type: "import_error"; reason: string }
  | { type: "wasm_unavailable"; reason: string }
  | { type: "error"; reason: string };
