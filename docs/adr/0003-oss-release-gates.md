# ADR 0003: open-source evidence and release gates

Date: 2026-08-04
Status: accepted

## Context

A working interface does not establish scientific coverage. Synthetic demos,
green CI, and a small valid corpus each answer different questions. The project
needs release gates that preserve those denominators and expose unsupported
cases.

## Decision

Maintain four evidence gates. Gates A, C, and D apply to every alpha release.
Gate B applies when a release makes a claim from a valid-public corpus. A
release without a revision-bound corpus receipt must say that no corpus gate
was run and must not use the historical receipt as release evidence.

### Gate A: supported raw inputs

The browser and CLI accept only their documented formats. Parsers reject
external XML entities, unsupported constructs, excessive sizes and counts, and
ambiguous atom mappings. Rust supplies exact findings for native and WASM
paths.

Gate A requires raw pass, warning, failure, malformed, and limit fixtures plus
native/WASM parity for deterministic scientific fields.

### Gate B: valid-public corpus

Each public system records a source URL, immutable identifier or revision,
license, retrieval date, and SHA-256. Identical payloads count once. Generated
variants from one source do not become independent systems.

The receipt reports:

- total candidates and completed systems;
- preparation failures and skip reasons;
- systems with an applicable predicate;
- findings by type;
- timing distribution and tool versions.

Controlled failures form a separate set. Each mutation records its valid
parent, changed field, expected predicate, and oracle. They measure known-case
behavior and never enter the valid-public false-positive denominator.

A statement such as "zero findings in the pinned 100-system corpus" must link
the receipt. A population-rate claim requires a confidence bound that supports
the stated rate.

The receipt under `docs/qa/receipts/2026-07-28-public-100/` predates the public
v0.1.0 source root and is not revision-bound. It is historical exploratory
evidence, not a v0.1.0 release gate.

### Gate C: built artifact

A clean clone produces the native binaries, Python package, WASM package, and
static site from pinned dependencies. Release checks cover licenses,
checksums, known-vulnerability audit scope, browser storage, request egress,
and native/WASM parity.

For an OCI release, both exact runtime child manifests must pass the hardened
smoke and a pinned Trivy scan for `HIGH` and `CRITICAL` OS and library findings,
including findings without a package fix. These checks run before final aliases
are created. A scanner error blocks promotion; a clean scan is bound only to
the recorded scanner and database revision.

Skipped checks block the release unless the release notes identify the missing
platform and omit the affected artifact.

### Gate D: public handoff

The source tag, static site, and downloadable artifact identify the same
revision. Release notes list supported predicates and inputs, tested platforms,
known gaps, and receipt links. A clean smoke run must reproduce the documented
exit codes and browser outcomes.

## Consequences

- Benchmark populations cannot be inflated with authored mutations.
- A fast scan says nothing about scientific coverage when no predicate applies.
- Release automation supplies provenance, not a broad correctness claim.
- A clean vulnerability scan is revision-bound evidence, not a claim that an
  image has no security risk.
- Maintainers publish failures and unsupported cases instead of filtering them
  after a run.
