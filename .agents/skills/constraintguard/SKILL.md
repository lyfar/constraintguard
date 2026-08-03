---
name: constraintguard
description: Build and verify the ConstraintGuard local molecular constraint checker.
---

# ConstraintGuard

1. Read `AGENTS.md`, `CONTEXT.md`, and the relevant ADR.
2. Preserve exact-vs-numerical and infrastructure-vs-clinical boundaries.
3. Core: Rust/Cargo with native and WASM parity. Adapters: Python, `uv`, Ruff,
   pytest. Web: React 19, Bun, Vite, Tailwind 4, customized shadcn/ui, Biome.
4. Contracts: `contracts/constraint-graph.schema.json` and
   `contracts/diagnostic-result.schema.json`.
5. Scientific evidence must be redistributable and recorded in repository
   provenance or a public immutable source.
6. Run the narrow checks while editing; run `mise run check` and the web gates
   before release.
7. Keep the browser static and local-first: no accounts, backend, or input
   egress.
