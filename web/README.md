# ConstraintGuard diagnostic viewer

Open-source local alpha for the bounded ConstraintGuard checks. Load an OpenMM
System XML with an optional single-model PDB, the bounded
`lammps-constraint-fixture-v0`, a normalized
`constraintguard-graph-v0`, or a bundled demo. The Rust/WASM importer and exact
checker run in a Web Worker; the UI reviews and exports the resulting
`constraintguard-diagnostic-v0`.

The System XML is required because it contains the target constraints. A PDB
alone is not a supported input. Export a matching pair from one OpenMM topology
with [OpenMM in five minutes](../docs/openmm-five-minutes.md).

The browser runs exact complete-triangle checks and static recognition of the
supported OpenMM hinge motif. It does not run the optional pinned OpenMM 8.5.2
`Reference` supplied-state numerical screen; that screen is CLI-only.

Raw files are processed locally and are not uploaded by the checker. The UI
does not implement geometry: mathematics lives in the Rust/WASM core. The
normalized graph is checked against the strict v0 schema before analysis.
Schema validation is a shape check, not independent certificate verification.

## Commands

```bash
bun install
bun run wasm:build
bun run wasm:parity
bun run dev
bun run lint
bun run typecheck
bun run test
bun run build
bun run e2e
```

## Flow

1. **Load** bounded raw OpenMM/LAMMPS input, a demo, or a normalized graph.
2. **Parse** raw input in Rust/WASM with byte and count limits.
3. **Validate** the normalized output with the strict Zod graph contract.
4. **Check** exact complete triangles and recognize the supported OpenMM hinge
   motif statically, off-thread through the imported local
   `@constraintguard/wasm` package. Checker failures are errors, never silent
   substitutions.
5. **Reference** a stored demo result only through an explicit **Stored result**
   action. It is labeled as stored, not computed.
6. **Export** the diagnostic or a `constraintguard-repro-v0` bundle with checker
   provenance.

A live browser run records a fresh run ID and timestamp. OpenMM imports use the
serialized `openmmVersion` when present and say `unknown` when it is absent.
Stored fixture reports remain under an explicit advanced action and are labeled
as stored, not computed.

## Boundaries

The viewer reports exactness only for the complete-triangle predicate and its
recorded exact operands. Static hinge recognition is a review warning, not a
numerical screen. The viewer does not certify a floating-point solver, force
field, biological validity, or clinical result. See `../CONTEXT.md` and
`../docs/adr/0001-local-experimental-checker.md`.

Browser import limits are 64 MiB for System XML, 128 MiB for PDB, 16 MiB for
LAMMPS/normalized JSON, two million atoms and five million constraints. OpenMM
parsing covers `Particles`, `Constraints`, standard periodic box vectors, and
ignores force/virtual-site bodies. LAMMPS support is the bounded JSON fixture,
not the general LAMMPS grammar. XML without PDB receives a deterministic
display-only line layout; it does not become geometric evidence.

Optional PDB pairing is fail-closed for non-sequential serials, alternate
locations, multiple models, unsupported elements, and incompatible
System-mass/PDB-element order. Serialized System XML has no atom identities, so
these checks cannot prove that same-order, mass-compatible files share topology
or provenance. Hydrogen-mass repartitioned, isotope-labelled, virtual-site, and
coarse-grained mappings require a future explicit mapping format; omit the PDB
until then.

When no complete constrained triangle or supported hinge exists, the UI says
**No applicable checks**. That presentation is neutral even though the frozen
v0 JSON status remains `pass` with exit `0`; automation must inspect the
coverage counters.
