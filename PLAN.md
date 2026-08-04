# Roadmap

ConstraintGuard develops as a free, local, open-source checker. The roadmap
expands scientific evidence before it expands scientific claims.

## Implemented

- Exact complete-triangle infeasibility and collinearity classification.
- Shared Rust core for native and WASM execution.
- Bounded OpenMM XML/PDB and project-specific LAMMPS fixture ingestion.
- Versioned graph and diagnostic contracts.
- Static browser viewer with Web Worker execution and JSON export.
- Historical 100-system public benchmark receipt, explicitly unbound from the
  public release, plus controlled pass/warn/fail smoke cases.
- Warning-only OpenMM issue 3603 profile defined in ADR 0004.
- Browser provenance bound to each run, a neutral no-applicable-checks state,
  and PDB chain/residue/atom identities.
- Non-root, multi-architecture OCI distribution with offline read-only smoke
  tests for exit codes `0`, `10`, `20`, and `30`.
- Versioned batch summary and item-error contracts, plus CI and Slurm handoffs.
- Revision-bound benchmark of the original OpenMM PR 5368 implementation.

## Alpha release contract

An alpha release is valid only when all of these conditions hold:

- all gates listed in `CONTEXT.md` pass from a clean clone;
- the source tag and archive checksum are public;
- the exact OCI tag is anonymously pullable and passes the documented smoke;
- the tagged static web build is deployed at
  <https://constraintguard.lyfar.com>;
- the production no-egress browser test passes;
- the tag documents supported inputs, limits, licenses, and known gaps.

Every alpha remains experimental even when every item above passes. Release
specific boundaries live under `docs/releases/`.

## Scientific validation

- Add more independent public systems that contain applicable constrained
  triangles.
- Collect redistributable real-world failures with an oracle set before tuning.
- Add an independent verifier for emitted exact certificates.
- Test every numerical warning against its pinned engine, version, platform,
  tolerance, and starting state.
- Record parse failures and unsupported inputs in the benchmark denominator.

Controlled mutations remain separate from valid-public systems.

## Engineering

- Keep native/WASM output parity for deterministic scientific fields.
- Preserve bounded parsing, cancellation, and browser memory limits.
- Publish reproducible dependency and no-egress receipts for release builds.
- Improve report minimization without changing the finding predicate.
- Add import/export for local work collections only after the single-run flow
  stays stable.

## Deferred

- General LAMMPS input parsing.
- GROMACS, OpenFF, or RDKit production adapters.
- Automatic repair.
- Hosted computation.
- General distance-matrix completion.
- Claims about full solver trajectories, force fields, biology, or medicine.
