import { z } from "zod";

/*
  Runtime + static contract for `contracts/diagnostic-result.schema.json`.
  This validates the SHAPE of a diagnostic result so the UI can distinguish a
  well-formed result from a malformed one. It deliberately does NOT re-derive
  any geometry — the mathematics stays in the Rust/WASM core. The evidence
  object is left open (`passthrough`) because the core may attach
  predicate-specific fields (e.g. gram_determinant) that the UI only displays.
*/

const vec3 = z.tuple([z.number(), z.number(), z.number()]);

export const sourceSchema = z.object({
  name: z.string(),
  format: z.string(),
  sha256: z.string().regex(/^[a-f0-9]{64}$/),
  engine: z.string(),
  engine_version: z.string(),
});

export const atomSchema = z.object({
  id: z.number().int().min(0),
  element: z.string(),
  label: z.string().optional(),
  position: vec3,
});

export const constraintSchema = z.object({
  id: z.string(),
  atom_ids: z.array(z.number().int().min(0)).length(2),
  target_distance: z.number().gt(0),
  unit: z.string().optional(),
});

export const severitySchema = z.enum(["info", "warning", "error"]);
export const kindSchema = z.enum([
  "exact_infeasibility",
  "degeneracy",
  "openmm_hinge_review",
  "numerical_instability",
  "invalid_input",
]);

export const findingSchema = z.object({
  id: z.string(),
  severity: severitySchema,
  kind: kindSchema,
  title: z.string(),
  explanation: z.string(),
  atom_ids: z.array(z.number().int().min(0)),
  constraint_ids: z.array(z.string()),
  evidence: z.looseObject({ predicate: z.string(), result: z.string() }),
  limitations: z.array(z.string()),
  remediation: z.object({
    action: z.string(),
    automatic: z.literal(false),
  }),
});

export const coverageSchema = z
  .object({
    exact_complete_triangles_examined: z.number().int().min(0),
    openmm_bounded_hinge_components_recognized: z.number().int().min(0),
    openmm_hinge_numerical_screens_evaluated: z.number().int().min(0),
    openmm_hinge_static_warnings: z.number().int().min(0),
  })
  .refine(
    (coverage) =>
      coverage.openmm_hinge_numerical_screens_evaluated + coverage.openmm_hinge_static_warnings ===
      coverage.openmm_bounded_hinge_components_recognized,
    "OpenMM hinge coverage categories must sum to recognized components",
  );

export const diagnosticResultSchema = z.object({
  schema_version: z.literal("constraintguard-diagnostic-v0"),
  run_id: z.string().min(1),
  created_at: z.string(),
  source: sourceSchema,
  summary: z.object({
    status: z.enum(["pass", "warn", "fail"]),
    finding_count: z.number().int().min(0),
    scan_ms: z.number().min(0),
    coverage: coverageSchema,
  }),
  model: z.object({
    atoms: z.array(atomSchema),
    constraints: z.array(constraintSchema),
  }),
  findings: z.array(findingSchema),
  provenance: z.object({
    tool_version: z.string(),
    math_sources: z.array(z.string()),
    limitations: z.array(z.string()),
  }),
});

export type Source = z.infer<typeof sourceSchema>;
export type Atom = z.infer<typeof atomSchema>;
export type Constraint = z.infer<typeof constraintSchema>;
export type Severity = z.infer<typeof severitySchema>;
export type FindingKind = z.infer<typeof kindSchema>;
export type Finding = z.infer<typeof findingSchema>;
export type DiagnosticResult = z.infer<typeof diagnosticResultSchema>;

export type ParseOutcome = { ok: true; result: DiagnosticResult } | { ok: false; error: string };

export function parseDiagnosticResult(input: unknown): ParseOutcome {
  const parsed = diagnosticResultSchema.safeParse(input);
  if (parsed.success) return { ok: true, result: parsed.data };
  const first = parsed.error.issues[0];
  const path = first?.path.join(".") || "(root)";
  return { ok: false, error: `${path}: ${first?.message ?? "invalid result"}` };
}
