# Evidence status

ConstraintGuard v0 has one public incident replay and authored exact-oracle controls.

| Claim | Evidence | Status |
| --- | --- | --- |
| The bounded OpenMM hinge screen can reproduce a known local expansion signal. | OpenMM issue #3603, reconstructed CC0 fixture, OpenMM 8.5.2 Reference replay. | Supported within the pinned profile. |
| Impossible and degenerate complete triangles are classified exactly. | Project-authored rational fixtures plus independent algebraic assertions. | Supported as controlled oracle tests, not as real incident recall. |
| Valid public molecular systems do not trigger the exact check often. | Historical RCSB-100 exploratory receipt. | Useful coverage evidence, but not bound to v0.1.0 and not a recall estimate. |
| ConstraintGuard detects general singular constraint matrices. | OpenMM #3856 is a counterexample with no complete triangle. | Unsupported. |
| ConstraintGuard makes Context creation faster. | No implementation replaces OpenMM Context creation. | Unsupported. |

The incident claim manifest is
[`fixtures/corpus/incidents-v0.json`](../../fixtures/corpus/incidents-v0.json). It records claim
classes, source references, fixture hashes, expected applicability, and expected results; repository
tests pin those fields. It is not a revision-bound execution receipt, and no v0.2 incident execution
receipt is committed. Any future receipt must bind the source revision, dirty state, native
executable SHA-256, toolchain, inputs, and full command. A receipt from a dirty checkout is diagnostic
only and cannot be a release claim.

See [OpenMM #3603](openmm-3603.md), [the public corpus note](../qa/corpus-benchmark.md), and
[the upstream decision](../upstream/openmm.md).
