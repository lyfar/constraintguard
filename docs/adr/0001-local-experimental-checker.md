# ADR 0001: local experimental constraint checker

Date: 2026-08-04
Status: accepted

## Context

Simulation engines cannot place every partial scientific check in a hot path.
Any such check adds cost while covering only a subset of invalid or unstable
systems. A separate preflight can spend more time on diagnosis and explain the
smallest covered failing subgraph.

The repository has one complete-triangle exact predicate, bounded input
adapters, a shared native/WASM core, and one pinned OpenMM numerical warning
profile. These capabilities do not form a general molecular validator.

## Decision

Maintain ConstraintGuard as free, Apache-2.0 experimental software. Ship a
local CLI and a static browser application. Keep execution independent from
simulation-engine hot paths.

Limit public claims to implemented predicates and committed receipts. The
project may add a new check only after it defines:

- the accepted input and applicability rule;
- the finding type and exact or numerical arithmetic domain;
- an independent oracle or pinned engine replay;
- failure behavior for missing context and unsupported cases.

## Consequences

- Exact findings and numerical warnings remain separate result types.
- Rust owns diagnostic mathematics for native and WASM paths.
- Python owns bounded engine-facing parsing. TypeScript owns browser
  coordination and rendering.
- The first UI reviews and exports reports. It does not edit or run a molecular
  model.
- An empty finding list means no covered predicate emitted a finding.
- The project can publish a negative benchmark or remove a check when evidence
  fails its contract.

## Rejected

- General molecular validation under the current name and evidence.
- A second mathematics implementation in Python or TypeScript.
- Automatic repair before a repair oracle exists.
- General simulation execution.
