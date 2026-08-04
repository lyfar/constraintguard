## Scope

Describe one reason to change and link the issue. State the supported behavior
before and after this pull request.

## Scientific and compatibility boundary

- Predicate or adapter contract affected:
- Exact, static, numerical, or orchestration-only:
- Applicability rule or count changed:
- Contract, CLI, exit-code, or OCI compatibility impact:
- Explicitly still unsupported:

## Evidence

- Independent oracle or reason no scientific oracle is needed:
- Pass, boundary, warning/finding, malformed, and unsupported cases:
- Native/WASM parity result when applicable:
- Revision-bound receipt or benchmark denominator when a claim depends on it:
- Fixture provenance, license, retrieval date, and SHA-256 when applicable:

## Verification

List exact commands and results. Explain every skipped gate and prerequisite.

- [ ] `mise run ci-rust-python`
- [ ] `mise run ci-web`
- [ ] `mise run oci-smoke` was rerun directly when diagnosing distribution or CLI orchestration
- [ ] Production headers, WASM artifact, and third-party notices were checked

## Contributor checklist

- [ ] The change fails closed on unsupported or ambiguous input.
- [ ] Diagnostic mathematics remains in the shared Rust core.
- [ ] No input-bearing network request or hosted computation was added.
- [ ] No fixture, benchmark, or green test is described as broader scientific proof.
- [ ] Documentation and release notes state the real limitations.
- [ ] I have the right to contribute every included source and fixture.
