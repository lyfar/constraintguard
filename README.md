# ConstraintGuard

ConstraintGuard catches impossible three-atom constraint loops before an
OpenMM `Context` is created. It also recognizes one bounded four-particle
OpenMM hinge pattern that needs numerical review.

Use the static app at <https://constraintguard.lyfar.com> or run the CLI from
source. Both paths use the same Rust diagnostic core. The browser processes
inputs in a Web Worker and offers local JSON export. ConstraintGuard has no
account system or application backend.

Start with [OpenMM in five minutes](docs/openmm-five-minutes.md). A System XML
is required because it contains the target constraints. A matching PDB is
optional and supplies coordinates plus readable atom identities.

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
If both counts are zero, the browser says **No applicable checks** instead of
presenting a green result. The JSON remains a v0 `pass` with exit `0`; consumers
must inspect coverage.

## Quick start

Use the browser without an account:

<https://constraintguard.lyfar.com>

Or run the official container with inputs mounted read-only:

```sh
mkdir -p output
docker pull ghcr.io/lyfar/constraintguard:v0.2.1
docker run --rm --network none \
  --mount "type=bind,src=$PWD,dst=/input,readonly" \
  --mount "type=bind,src=$PWD/output,dst=/output" \
  ghcr.io/lyfar/constraintguard:v0.2.1 \
  check openmm /input/system.xml \
    --pdb /input/positions.pdb \
    --engine-version 8.5.2 \
    --output /output/report.diagnostic.json
```

See [Distribution](docs/distribution.md) for the hardened read-only command,
digest pinning, GitHub Actions, Slurm, and the supported source path. Python
wheels and PyPI are not supported in v0.2.

For a source checkout, install the pinned toolchains:

```sh
mise install
uv sync
bun install --cwd web --frozen-lockfile --ignore-scripts
(cd web && bun x playwright install chromium)
```

Run all local gates:

```sh
mise run ci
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
| `0` | no covered violation found, or no applicable checks; inspect coverage |
| `10` | warning |
| `20` | exact failure |
| `30` | input error |
| `70` | internal error |

See [the CLI contract](docs/cli.md) for input limits, stdout/stderr behavior,
batch schemas, overwrite policy, and the OpenMM warning profile.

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

The bounded evidence search found one public positive incident,
[OpenMM #3603](docs/evidence/openmm-3603.md). ConstraintGuard reconstructs the
reported four-particle topology and emits a local expansion signal on the
pinned OpenMM 8.5.2 Reference profile. This does not predict general CCMA
convergence or a full trajectory.

No independent public incident for an impossible or strictly degenerate
complete equality triangle was found in the bounded search. Those checks are
verified by authored exact-oracle cases. OpenMM #3856 is a documented singular
constraint system with no complete triangle and is not detected by v0. The
[incident corpus](fixtures/corpus/incidents-v0.json) records these claim
classes, fixture hashes, and remote-only counterexamples.

The repository also retains a historical exploratory receipt for 100 prepared
RCSB systems. It predates revision binding and is not a v0.2 release gate or
evidence of recall. The recorded run completed with zero pipeline errors and
zero findings. Eighteen systems contained 707 applicable complete constrained
triangles; the other 82 tested parsing and no-finding behavior without
exercising the triangle predicate.

Zero findings in 100 systems does not establish a population false-positive
rate below 0.1%. The one-sided 95% upper bound with zero observed events is
about 2.95%. Read the [benchmark scope and replay
instructions](docs/qa/corpus-benchmark.md) before citing it.

The original upstream validation PR was benchmarked against its exact base in
30 randomized process pairs. Its mandatory `Context` implementation added a
paired median `0.258 ms` (`13.7%`) to a 100,000-particle system with no
constraints and `1.893 ms` (`39.4%`) to 10,000 independent rigid-water
triangles on this arm64 Reference run. The result blocks renewed advocacy for
that implementation; read the
[revision-bound receipt](docs/qa/receipts/2026-08-04-openmm-pr5368/README.md)
and [upstream decision](docs/upstream/openmm.md).

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md) before proposing a check or adapter.
Scientific claims need a bounded contract, independent oracle, and
redistributable provenance. Report security issues through
[SECURITY.md](SECURITY.md), not a public issue.

Contributor routes: [add an adapter](docs/contributing/adapters.md),
[add a predicate](docs/contributing/predicates.md), and
[support policy](SUPPORT.md). See the [v0.2.1 release notes](docs/releases/v0.2.1.md)
for tested surfaces and known gaps.

## License and citation

ConstraintGuard-owned code and documentation use the
[Apache License 2.0](LICENSE). Project-authored fixture files use
[CC0-1.0](fixtures/LICENSE). Third-party components, source records, and quoted
license texts retain their stated terms. See [ATTRIBUTION.md](ATTRIBUTION.md),
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), and
[fixture provenance](fixtures/PROVENANCE.md).

Citation metadata lives in [CITATION.cff](CITATION.cff).
