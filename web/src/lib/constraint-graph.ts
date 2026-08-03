import { z } from "zod";

/*
  Input contract — `contracts/constraint-graph.schema.json`. The UI loads this
  graph and hands it to the WASM checker in a Web Worker. Numeric fields arrive
  as decimal strings in the contract; we keep them as strings and only coerce
  for display, matching the exact-value discipline of the core.
*/

const decimal = z.string().regex(/^(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?$/);

export const graphSourceSchema = z
  .object({
    name: z.string(),
    format: z.string(),
    sha256: z.string().regex(/^[a-f0-9]{64}$/),
    engine: z.string(),
    engine_version: z.string(),
  })
  .strict();

export const constraintGraphSchema = z
  .object({
    schema_version: z.literal("constraintguard-graph-v0"),
    source: graphSourceSchema,
    atoms: z.array(
      z
        .object({
          id: z.number().int().min(0),
          element: z.string(),
          label: z.string().optional(),
          position_nm: z.tuple([z.number(), z.number(), z.number()]).optional(),
        })
        .strict(),
    ),
    constraints: z.array(
      z
        .object({
          id: z.string(),
          atom_ids: z.array(z.number().int().min(0)).length(2),
          original_value: decimal,
          original_unit: z.string(),
          normalized_nm: decimal,
        })
        .strict(),
    ),
  })
  .strict();

export type ConstraintGraph = z.infer<typeof constraintGraphSchema>;
