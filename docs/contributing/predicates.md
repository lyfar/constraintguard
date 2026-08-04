# Adding a predicate

A predicate is a named, bounded question with an explicit applicability rule
and an independently reviewable oracle. ConstraintGuard does not accept a new
predicate whose completion condition is merely “looks useful on examples.”

## Proposal contract

Before implementation, write down:

- the mathematical or numerical statement and all operands;
- the applicability condition and the exact count reported when it is tested;
- one of `exact`, `static`, or `numerical`, with a reason for that class;
- pass, warning, finding, and inconclusive semantics;
- the independent oracle and its provenance;
- known counterexamples and out-of-scope systems; and
- the diagnostic fields and remediation text a user can audit.

An exact predicate may use exact serialized operands. A static predicate may
recognize a bounded structural motif without predicting a trajectory. A
numerical predicate needs a pinned engine version, platform, supplied state,
tolerance, algorithm version, and reproducible receipt. A local numerical
signal must not be described as solver convergence or failure of a full
trajectory.

## Implementation rules

1. Put diagnostic mathematics in `constraintguard-core`. Python and TypeScript
   remain orchestration layers.
2. Increment an explicit applicability counter even when no finding is
   emitted. Zero findings without coverage is not positive evidence.
3. Preserve exact-real decisions separately from floating-point policy.
4. Emit warning and finding severities consistently with CLI exit codes.
   Warnings exit `10`; exact infeasibility findings exit `20`.
5. Reject unsupported context before analysis. Do not silently skip a required
   operand and report pass.
6. Version changed algorithms and contract envelopes. Keep old receipts tied
   to the revision and algorithm that produced them.

## Required cases

Each predicate needs:

- a pass case with non-zero applicability;
- a boundary case;
- a known finding or warning case;
- a valid but non-applicable case;
- malformed and unsupported context cases;
- adversarial sizes that exercise the stated complexity bound; and
- native/WASM deterministic-field parity when the browser exposes it.

The oracle must be independent of the new implementation. A fixture generated
by the same formula can be useful for regression, but it is not independent
validation by itself. Valid-public corpus evidence and controlled mutations
remain separate denominators.

## Claim review

The pull request and release note must say exactly:

- what the predicate can establish;
- what it cannot establish;
- how many applicable instances were tested; and
- where the revision-bound machine-readable receipt lives.

Maintainers may merge a correct bounded predicate with negative or partial
results. They must not broaden the claim to create a stronger release story.
