# ConstraintGuard

ConstraintGuard is an experimental, local checker for two bounded predicates
over molecular distance-constraint inputs.

Use the static app at <https://constraintguard.lyfar.com> or run the CLI from
source. Both paths use the same Rust diagnostic core. The browser processes
inputs in a Web Worker and offers local JSON export. ConstraintGuard has no
account system or application backend.

The browser runs exact complete-triangle checks and static recognition of the
supported OpenMM hinge motif. The optional pinned OpenMM 8.5.2 `Reference`
supplied-state numerical screen is available only through the native CLI.

> [!CAUTION]
> ConstraintGuard is research software. It does not validate a simulation,
> certify solver convergence, assess a force field, or establish biological or
> clinical safety.

## Checks in v0

ConstraintGuard implements two narrow checks with different runtime surfaces:

- It classifies each complete three-vertex constraint subgraph using exact
  arithmetic over the serialized decimal target distances. An impossible
  triangle is a failure. Exact equality at the triangle boundary is a
  collinearity warning.
- The browser and CLI recognize one four-particle, five-constraint OpenMM motif
  statically. The native CLI can additionally evaluate a pinned OpenMM 8.5.2
  `Reference` supplied-state warning profile when the required context is
  present. That numerical screen is not part of the browser build. Its result
  is a local expansion signal, not a solver certificate.

The checker does not solve arbitrary sparse distance geometry. It does not
predict trajectory failures or cover general LAMMPS syntax.

## Supported inputs

| Input | Support |
| --- | --- |
| OpenMM System XML | Particles, constraints, and standard periodic box vectors |
| Optional PDB | One bounded coordinate model with fail-closed particle pairing |
| LAMMPS | Project fixture format `lammps-constraint-fixture-v0` only |
| Normalized JSON | `constraintguard-graph-v0` |

The output follows `contracts/diagnostic-result.schema.json`. Every report
records how many triangles and bounded OpenMM components the checker examined.
"No covered violation found" applies to those counts only.

## Quick start

Install the toolchains pinned in the repository:

```sh
mise install
uv sync
```

Run all local gates:

```sh
mise run check
```

Check raw OpenMM input:

```sh
uv run constraintguard check openmm system.xml \
  --pdb positions.pdb \
  --engine-version 8.5.2 \
  --platform Reference \
  --tolerance 0.001 \
  --confirm-particle-order \
  --output report.diagnostic.json
```

Normalize supported engine input without running a broad simulation:

```sh
uv run constraintguard ingest openmm-xml system.xml graph.json \
  --engine-version 8.5.2 \
  --pdb positions.pdb

uv run constraintguard ingest lammps-fixture constraints.json graph.json
```

Run a batch from a manifest:

```sh
uv run constraintguard batch manifest examples/openmm-demo-batch.json \
  --output-dir benchmark-results/demo-batch
```

The CLI uses stable exit codes:

| Code | Meaning |
| ---: | --- |
| `0` | no covered violation found |
| `10` | warning |
| `20` | exact failure |
| `30` | input error |
| `70` | internal error |

See [the CLI contract](docs/cli.md) for input limits, overwrite policy, batch
semantics, and the OpenMM warning profile.

## Browser development

```sh
bun install --cwd web
bun run --cwd web wasm:parity
bun run --cwd web lint
bun run --cwd web typecheck
bun run --cwd web test
bun run --cwd web build
bun run --cwd web e2e
```

The app accepts supported raw OpenMM files, the bounded LAMMPS fixture, or a
normalized graph. It renders findings and exports the diagnostic or a
reproduction bundle. See [web/README.md](web/README.md) for browser limits.

## Evidence

The repository retains a historical exploratory benchmark receipt for 100
prepared RCSB systems. It is not bound to the v0.1.0 source revision and is not
a v0.1.0 release gate or evidence of recall or speedup. The recorded run
completed with zero pipeline errors and zero findings. Eighteen systems
contained 707 applicable complete constrained triangles. The other 82 systems
tested parsing and no-finding behavior without exercising the triangle
predicate.

Zero findings in 100 systems does not establish a population false-positive
rate below 0.1%. The one-sided 95% upper bound with zero observed events is
about 2.95%. Read the [benchmark scope and replay
instructions](docs/qa/corpus-benchmark.md) before citing it.

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md) before proposing a check or adapter.
Scientific claims need a bounded contract, independent oracle, and
redistributable provenance. Report security issues through
[SECURITY.md](SECURITY.md), not a public issue.

## License and citation

ConstraintGuard-owned code and documentation use the
[Apache License 2.0](LICENSE). Project-authored fixture files use
[CC0-1.0](fixtures/LICENSE). Third-party components, source records, and quoted
license texts retain their stated terms. See [ATTRIBUTION.md](ATTRIBUTION.md),
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), and
[fixture provenance](fixtures/PROVENANCE.md).

Citation metadata lives in [CITATION.cff](CITATION.cff).
