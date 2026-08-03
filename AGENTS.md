# ConstraintGuard contributor guide

ConstraintGuard is an Apache-2.0 experimental checker for bounded molecular
distance-constraint failures. It runs locally through the CLI or static web
application.

## Read first

1. `CONTEXT.md`
2. `docs/adr/0001-local-experimental-checker.md`
3. The nearest subsystem README

## Truth boundary

- Exact geometry checks certify only the named predicate over the recorded
  exact operands.
- Keep exact-real mathematics separate from floating-point tolerance policy.
- Do not claim arbitrary sparse or noisy distance completion.
- Do not claim verification of OpenMM, LAMMPS, a force field, biological
  validity, a therapy, or a clinical result.
- A green test proves the tested contract and corpus only.
- Preserve the difference between a finding, a warning, and an unsupported
  input.

## Project boundary

- Supported raw inputs are OpenMM System XML with an optional bounded PDB model
  and `lammps-constraint-fixture-v0` JSON.
- The normalized input contract is
  `contracts/constraint-graph.schema.json`.
- The output contract is `contracts/diagnostic-result.schema.json`.
- Rust owns the diagnostic mathematics. Python and TypeScript must not
  reimplement it.
- The web application must remain a static local checker. Input files stay in
  browser memory unless the user exports them.
- Hosted computation and silent network transfer are outside scope.

## Stack

- Rust 1.96, Cargo, `wasm-bindgen`, and `wasm-pack`.
- Python 3.12, `uv`, Ruff, and pytest.
- React 19, TypeScript, Bun, Vite, Tailwind CSS 4, and Biome.
- Browser computation runs in a Web Worker against the same Rust core used by
  the native path.

## Change rules

- Preserve unrelated work and keep edits feature-local.
- Keep contracts versioned and fail closed on unsupported input.
- Record source URL, immutable revision, license, retrieval date, and SHA-256
  for imported scientific fixtures.
- Keep authored fixtures under `fixtures/LICENSE` (CC0-1.0). Project code and
  documentation use Apache-2.0.
- Update benchmark claims only with a committed machine-readable receipt.
- Avoid adding a second checker implementation for convenience.

## Verification

Run the complete repository gate when your change crosses subsystems:

```sh
mise run check
```

Useful narrow gates:

```sh
cargo test --workspace
uv run pytest
bun run --cwd web lint
bun run --cwd web typecheck
bun run --cwd web test
bun run --cwd web wasm:parity
bun run --cwd web build
```

Report skipped checks and the missing prerequisite. Do not describe a skipped
check as passing.
