# OpenMM PR 5368 Context-creation benchmark

Date: 2026-08-04

The original OpenMM patch adds complete-triangle validation inside every `Context` constructor. This
receipt compares the exact public PR head with its base:

- base: `e91a4d9e5a21bcefdbd9468df7a6d296788108b5`;
- PR head: `ed57db2fb7d88615f2d57288872214909b7aae97`;
- platform: OpenMM `Reference`;
- machine: arm64 macOS 26.5.1;
- compiler: Apple clang 21.0.0;
- 30 independent base/head processes per topology and size;
- base/head order randomized within each pair using seed `5368`;
- timed interval: full `Context` construction and destruction; `System` construction excluded.

The machine-readable receipt is [`context-benchmark.json`](context-benchmark.json), SHA-256
`960b19a55d4ea4895abcf6b55e7441bf5e0132d445c9f20a998de1dac0077fb9`. The probe source is
[`benchmarks/openmm-pr5368/context_creation.cpp`](../../../../benchmarks/openmm-pr5368/context_creation.cpp)
and is hash-bound inside the JSON.

## Results

`Size` is particles for `none` and `chain`, constrained leaves for `star`, and independent motif
copies for the other workloads. The final column is the bootstrap 95% interval for the paired
percentage median.

| Topology | Size | Base median ms | PR median ms | Paired median delta ms | Paired median delta | 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 1000 | 0.456 | 0.476 | 0.011 | 2.3% | -8.7% to 6.6% |
| none | 10000 | 0.572 | 0.593 | 0.017 | 3.4% | -2.0% to 9.0% |
| none | 100000 | 1.946 | 2.246 | 0.258 | 13.7% | 9.3% to 16.4% |
| chain | 1000 | 1.400 | 1.498 | 0.093 | 6.6% | 2.4% to 9.9% |
| chain | 10000 | 30.396 | 32.230 | 2.453 | 8.3% | 2.9% to 13.5% |
| hbond | 250 | 1.564 | 1.702 | 0.125 | 8.0% | 3.3% to 11.1% |
| hbond | 2500 | 12.497 | 13.069 | 0.407 | 3.5% | -5.2% to 13.1% |
| star | 100 | 1.123 | 1.152 | 0.050 | 4.4% | -3.0% to 7.8% |
| star | 1000 | 21.019 | 21.090 | 0.004 | 0.0% | -0.8% to 2.5% |
| water | 100 | 0.427 | 0.458 | 0.027 | 6.4% | -2.1% to 11.4% |
| water | 1000 | 0.834 | 1.034 | 0.190 | 24.6% | 19.5% to 27.5% |
| water | 10000 | 4.981 | 6.725 | 1.893 | 39.4% | 34.7% to 41.8% |
| unequal triangle | 1 | 0.755 | 0.752 | 0.015 | 2.0% | -5.9% to 6.2% |
| unequal triangle | 1000 | 5.026 | 5.277 | 0.273 | 5.7% | 1.1% to 10.5% |
| unequal triangle | 10000 | 281.927 | 324.493 | 27.286 | 9.4% | -3.6% to 33.3% |
| hinge | 1 | 1.015 | 1.011 | -0.009 | -1.0% | -4.4% to 7.0% |
| hinge | 1000 | 13.385 | 14.391 | 0.698 | 5.3% | 0.9% to 13.2% |

## Decision

The original mandatory-Context patch fails the project's triage budget of median overhead no greater
than `max(1%, 0.1 ms)` on several ordinary workloads. The clearest signals are 100,000 particles
with no constraints (`+0.258 ms`, `+13.7%`) and 10,000 independent rigid-water triangles
(`+1.893 ms`, `+39.4%`). This budget is not an OpenMM acceptance standard, but the result is enough
to stop advocating the current data structure in every Context.

No comment should be posted upstream from this receipt alone. The harness is Reference-only,
synthetic, excludes `System` construction, and does not measure peak RSS or allocation count. A
replacement design needs a lower-overhead adjacency representation and the broader protocol in
[`docs/upstream/openmm.md`](../../../upstream/openmm.md).
