# Contributor guides

Read `CONTEXT.md`, `AGENTS.md`, and the relevant ADR before changing behavior.
These focused guides cover the two additions that most often risk broadening
the project's scientific claim:

- [Adding an adapter](adapters.md)
- [Adding a predicate](predicates.md)

Use the bug issue form for implementation defects and the scientific
correctness form when the disputed result depends on a predicate, applicability
rule, or independent oracle. Security reports belong in a private GitHub
security advisory.

Run `mise run ci` before review. The Rust/Python CI sub-gate includes the OCI
smoke; `mise run oci-smoke` is available as a narrow rerun. Report every
skipped gate and its missing prerequisite.
