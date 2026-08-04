# OpenMM issue 3603 replay

## Public symptom

[OpenMM issue #3603](https://github.com/openmm/openmm/issues/3603) reports a feasible constrained
cholesterol fragment whose constraint iterations diverge at tighter tolerances. The maintainer's
[matrix analysis](https://github.com/openmm/openmm/issues/3603#issuecomment-1130135854) says a
solution exists and a modest condition number does not explain the behavior. A later
[damping experiment](https://github.com/openmm/openmm/issues/3603#issuecomment-1131985806) converges
for that case but is explicitly not a general repair.

ConstraintGuard does not redistribute the user's attachment. The project fixture is a CC0
reconstruction from the reported numeric facts; its provenance and hashes are in
[`fixtures/PROVENANCE.md`](../../fixtures/PROVENANCE.md).

## Reproduce

```sh
uv run constraintguard check openmm \
  fixtures/openmm/issue-3603.system.xml \
  --pdb fixtures/openmm/issue-3603.pdb \
  --engine-version 8.5.2 \
  --platform Reference \
  --tolerance 1e-4 \
  --confirm-particle-order \
  --output /tmp/constraintguard-openmm-3603.json
```

Expected bounded result:

- diagnostic status `warn` and exit `10`;
- two exact complete triangles and one supported hinge component;
- numerical result `risk-signal`;
- spectral radius near `1.7572297864692703`;
- finite-difference and Schur validation errors within the limits in ADR 0004.

Run `scripts/verify_openmm_852_fixture.py` to deserialize the original XML and replay OpenMM itself
on the 8.5.2 Reference platform.

## What this supports

ConstraintGuard recognizes the linked topology and, on one pinned supplied-state OpenMM profile,
emits a local expansion signal. This is not a general CCMA convergence predictor, a proof that a
trajectory will fail, or a certificate for the full system. The exact details and fail-closed
conditions are in [ADR 0004](../adr/0004-openmm-ccma-hinge-screen.md).

No independent public incident for an impossible or strictly degenerate complete equality triangle
was found in the bounded evidence search. Those exact predicates remain supported by synthetic
oracle cases only.
