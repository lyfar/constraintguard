# Context

## Purpose

ConstraintGuard checks two bounded predicates over molecular
distance-constraint inputs. It is free, open-source, experimental software.
The project ships a local CLI and a static browser application. It has no
server runtime or user database.

The current loop is:

```text
supported input -> normalized constraint graph
  -> browser: exact complete-triangle check + static OpenMM hinge recognition
  -> CLI: the same checks + optional pinned OpenMM 8.5.2 Reference screen
  -> diagnostic JSON -> local review and export
```

## Implemented capability

The checker classifies complete three-vertex constraint subgraphs from exact
serialized decimal targets. It detects exact triangle infeasibility and reports
exact collinearity as a warning.

A separate warning-only screen covers the four-particle, five-constraint motif
from OpenMM issue 3603 under the pinned profile in
`docs/adr/0004-openmm-ccma-hinge-screen.md`. Its numerical result is a
supplied-state local expansion signal. It does not certify convergence or
failure of the full solver trajectory.

The browser performs only exact complete-triangle checks and static recognition
of that hinge motif. The optional pinned OpenMM 8.5.2 `Reference`
supplied-state numerical screen is available only through the native CLI.

Every result records applicability counts. A result with no finding means that
the counted checks emitted no covered violation. It says nothing about sparse
distance consistency, general solver stability, a force field, or biology.

## Supported inputs

- OpenMM System XML constraints and particles, with an optional bounded
  single-model PDB coordinate file.
- `lammps-constraint-fixture-v0`, a project-specific JSON test format.
- `constraintguard-graph-v0`, the normalized graph contract.

ConstraintGuard does not parse general LAMMPS input. OpenMM support covers the
fields named in the adapter and browser documentation. Unknown or ambiguous
input fails closed.

## Architecture

```text
crates/
  constraintguard-core/  exact predicates and typed diagnostics
  constraintguard-wasm/  browser import and WASM interface
  constraintguard-cli/   native graph checker

src/constraintguard/
  adapters/              bounded engine ingestion
  benchmark/             public corpus replay
  cli.py                 local raw-input surface

web/
  static React viewer
  Web Worker using the shared WASM core

contracts/
  versioned JSON schemas

fixtures/
  redistributable tests and provenance
```

Rust is the source of truth for diagnostic mathematics. Python handles the
OpenMM-facing file ecosystem. TypeScript coordinates browser input, worker
execution, rendering, and export.

The browser reads source files into local memory and runs the checker in a Web
Worker. Static hosting serves application assets. The scientific input does
not need an application backend.

## Current evidence

The repository retains a historical exploratory receipt for 100 prepared RCSB
systems. It is unbound to v0.1.0 and is neither a v0.1.0 release gate nor
evidence of recall or speedup. The recorded run had zero pipeline errors and
zero findings. Only 18 systems contained an applicable complete constrained
triangle, for 707 triangles total. The maximum measured end-to-end time was
45.142 ms on the recorded machine. These results describe that corpus and run
only.

See `docs/qa/corpus-benchmark.md` and the machine-readable receipt under
`docs/qa/receipts/2026-07-28-public-100/`.

The repository also includes controlled pass, boundary-warning, and
exact-failure fixtures. Controlled mutations measure known-case behavior and
never enter the valid-public denominator.

## Release standard

An alpha release requires:

1. A clean clone passes the Rust, Python, schema, native/WASM parity, web unit,
   production-build, and browser smoke gates.
2. The browser runs the supported raw-input smoke cases without input egress.
3. Source and fixture licenses, provenance, and checksums are present.
4. The release notes state the supported predicates, inputs, known gaps, and
   tested tool versions.
5. The static site and downloadable source point to the same tagged revision.

The project may publish partial or negative scientific results. Maintainers
must not broaden claims to make a release look complete.

## License boundary

ConstraintGuard-owned code and documentation use Apache-2.0. Project-authored
fixture files under `fixtures/` use CC0-1.0. Third-party components, source
records, and quoted license texts retain their stated terms as recorded in
`ATTRIBUTION.md`, `THIRD_PARTY_NOTICES.md`, and `fixtures/PROVENANCE.md`.
