/* tslint:disable */
/* eslint-disable */

export function analyze(graph_json: string, run_id: string, created_at: string): string;

/**
 * Analyze a graph with a separate versioned OpenMM numerical context.
 */
export function analyze_openmm(graph_json: string, context_json: string, run_id: string, created_at: string): string;

/**
 * Analyze a normalized graph with deterministic metadata for the local demo.
 */
export function check_graph(graph_json: string): string;

/**
 * Parse ConstraintGuard's bounded LAMMPS JSON fixture locally.
 */
export function import_lammps_fixture(payload: string, name: string): string;

/**
 * Parse a bounded OpenMM System XML and optional single-model PDB locally.
 */
export function import_openmm(system_xml: string, pdb: string | null | undefined, system_name: string, pdb_name: string | null | undefined, engine_version: string): string;

/**
 * Parse a bounded OpenMM XML/PDB pair and preserve its numerical context.
 */
export function import_openmm_analysis(system_xml: string, pdb: string, system_name: string, pdb_name: string, openmm_version: string, platform: string, tolerance: string, particle_order_confirmed: boolean): string;

export type InitInput = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

export interface InitOutput {
    readonly memory: WebAssembly.Memory;
    readonly analyze: (a: number, b: number, c: number, d: number, e: number, f: number) => [number, number, number, number];
    readonly analyze_openmm: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => [number, number, number, number];
    readonly check_graph: (a: number, b: number) => [number, number, number, number];
    readonly import_lammps_fixture: (a: number, b: number, c: number, d: number) => [number, number, number, number];
    readonly import_openmm: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number) => [number, number, number, number];
    readonly import_openmm_analysis: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number, n: number, o: number) => [number, number, number, number];
    readonly __wbindgen_externrefs: WebAssembly.Table;
    readonly __wbindgen_malloc: (a: number, b: number) => number;
    readonly __wbindgen_realloc: (a: number, b: number, c: number, d: number) => number;
    readonly __externref_table_dealloc: (a: number) => void;
    readonly __wbindgen_free: (a: number, b: number, c: number) => void;
    readonly __wbindgen_start: () => void;
}

export type SyncInitInput = BufferSource | WebAssembly.Module;

/**
 * Instantiates the given `module`, which can either be bytes or
 * a precompiled `WebAssembly.Module`.
 *
 * @param {{ module: SyncInitInput }} module - Passing `SyncInitInput` directly is deprecated.
 *
 * @returns {InitOutput}
 */
export function initSync(module: { module: SyncInitInput } | SyncInitInput): InitOutput;

/**
 * If `module_or_path` is {RequestInfo} or {URL}, makes a request and
 * for everything else, calls `WebAssembly.instantiate` directly.
 *
 * @param {{ module_or_path: InitInput | Promise<InitInput> }} module_or_path - Passing `InitInput` directly is deprecated.
 *
 * @returns {Promise<InitOutput>}
 */
export default function __wbg_init (module_or_path?: { module_or_path: InitInput | Promise<InitInput> } | InitInput | Promise<InitInput>): Promise<InitOutput>;
