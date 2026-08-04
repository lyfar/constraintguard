# OpenMM upstream position

ConstraintGuard is an external preflight tool. No upstream comment or code change is part of the
v0.2 release.

## Current public state

As verified on 2026-08-04, [OpenMM PR #5368](https://github.com/openmm/openmm/pull/5368) is open at
head `ed57db2fb7d88615f2d57288872214909b7aae97` against base
`e91a4d9e5a21bcefdbd9468df7a6d296788108b5`. The maintainer's
[blocking question](https://github.com/openmm/openmm/pull/5368#issuecomment-5074250860) is concrete:
the proposed validation adds cost to every Context while detecting only one class of singular
constraint matrix.

ConstraintGuard does not answer that objection by existing. The external tool moves the bounded
check out of Context creation and makes its coverage visible.

The [paired Context benchmark](../qa/receipts/2026-08-04-openmm-pr5368/README.md) now confirms the
cost objection for the original patch. On this arm64 Reference run, the PR added a paired median
`0.258 ms` (`13.7%`) to a 100,000-particle system with no constraints and `1.893 ms` (`39.4%`) to
10,000 independent rigid-water triangles. The current mandatory-Context implementation is therefore
not a candidate for renewed upstream advocacy.

## Placement decision

| Placement | User cost | Coverage visibility | v0.2 decision |
| --- | --- | --- | --- |
| Mandatory validation in every OpenMM Context | Paid by every user and Context. | Easy to mistake for broad validation. | Do not recommend without accepted overhead and coverage evidence. |
| Opt-in OpenMM debug validation | Paid only when enabled. | Can live near solver internals. | Plausible future upstream design. |
| External ConstraintGuard preflight | Explicit separate invocation. | Coverage and limitations are reported. | Current supported path. |
| OpenMM regression tests only | No production cost. | Protects known cases, not arbitrary user input. | Appropriate for narrow upstream reproductions. |

## Evidence required before upstream contact

1. Replace the original `vector<map<...>>` implementation with a lower-overhead design, then rebase
   it onto the current OpenMM base.
2. Benchmark base and replacement in randomized paired order across no-constraint, sparse chain, HBond,
   high-degree star, rigid-water, unequal-triangle, and issue-3603 topologies.
3. Measure full Context creation, the validation block alone, peak RSS, and allocations. Report
   median, p95, paired delta, and bootstrap 95% intervals.
4. Include failure-path placement at the first, middle, and last invalid triangle.
5. Show the known coverage counterexample from OpenMM #3856 and avoid the term "general constraint
   validation."

An internal release budget may be used to decide whether more work is worthwhile, but it is not an
OpenMM acceptance criterion. The maintainer must set the upstream threshold.

## Stop conditions

- Any material regression on no-constraint or ordinary HBond workloads requires a new data
  structure or removal from Context creation.
- Failure to reproduce #3603 on the pinned profile removes the case-study claim.
- No independent exact-invalid incident means PR #5368 must not be sold as general protection.
- No upstream message is sent until the benchmark artifact and coverage matrix are public and
  revision-bound.
