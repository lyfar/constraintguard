# Adding an adapter

An adapter converts one bounded external syntax into a versioned
ConstraintGuard graph or analysis-input contract. It does not perform
diagnostic mathematics and it does not imply support for an entire simulation
engine.

## Start with an acceptance contract

Open an issue before implementation and name:

- the exact upstream format and immutable version or grammar;
- accepted sections, attributes, units, encodings, and size/count limits;
- rejected or ambiguous constructs;
- the identity rule joining optional files, such as System particles to PDB
  records;
- the output schema version and source-provenance fields; and
- whether the adapter is native-only or must also run in the browser.

Do not label a project-specific fixture grammar as general engine support. The
current `lammps-constraint-fixture-v0` input is intentionally not a LAMMPS input
parser.

## Implementation rules

1. Preserve serialized decimal operands until the shared Rust core consumes
   them. Do not introduce a Python or TypeScript tolerance policy.
2. Normalize only units with a documented, context-independent conversion.
   Scale-free reduced units remain replay-only when no physical conversion is
   justified.
3. Reject unknown sections, external entities, excessive expansion, invalid
   counts, non-finite values, and ambiguous identity mappings. Never guess atom
   order from a matching count.
4. Hash the raw accepted inputs and retain filenames, declared engine version,
   adapter version, and transformation notes in the source record.
5. Keep output deterministic for identical inputs. Errors are input errors,
   not scientific findings.
6. If the browser accepts the format, implement equivalent bounded ingestion
   in the WASM crate and prove Python/WASM output parity. TypeScript may
   coordinate file loading but must not become a second parser.

## Evidence and tests

Add the smallest fixture set that establishes:

- a valid input with no applicable predicate;
- a valid input that reaches every intended applicability path;
- boundary decimal and unit cases;
- malformed, oversized, unsupported, and ambiguous cases;
- signed coordinates or identifiers when the grammar allows them; and
- byte- or field-equivalent Python/WASM normalization when browser support is
  claimed.

Imported scientific fixtures need a source URL, immutable revision, license,
retrieval date, and SHA-256 in `fixtures/PROVENANCE.md`. Project-authored
fixtures belong under `fixtures/LICENSE` and CC0-1.0. Update attribution and
third-party notices when terms require it.

Run `mise run ci-rust-python`; for browser adapters also run `mise run ci-web`.
A clean build is not adapter parity: inspect the produced graph fields and
exercise the production worker path.

## Review boundary

The pull request must state what remains unsupported and give one example that
fails closed. Adding an accepted syntax does not establish that its upstream
engine is correct, numerically stable, scientifically valid, or clinically
meaningful.
