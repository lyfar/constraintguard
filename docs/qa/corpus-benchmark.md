# Public corpus and benchmark lane

Date: 2026-07-28

## Historical result

The committed receipt was generated on 2026-07-28 before the public v0.1.0
source root. It does not record a ConstraintGuard revision, executable hash, or
the resolved OpenMM/PDBFixer versions, so it is preserved as historical
exploratory evidence and is not a release gate for v0.1.0.

That run passed its narrow technical corpus checks on the recorded machine:

- 100 independent public RCSB PDB entries completed;
- 0 pipeline errors and 0 findings on the valid-public denominator;
- 0.0000% observed false-positive rate;
- 18 systems contained 707 applicable complete constrained triangles;
- 56,333 atoms and 25,230 constraints were scanned;
- end-to-end median 13.489 ms, p95 27.005 ms, maximum 45.142 ms;
- the separate controlled exact suite classified 3/3 pass, boundary-warning,
  and exact-failure cases correctly.

This describes the recorded arm64 Mac run only. It does not establish the same
result for the public release, measure recall on independent real-world
failures, or support a broad validation claim.

Machine-readable and Markdown receipts are under
`docs/qa/receipts/2026-07-28-public-100/`.

## What counts as valid public

Each denominator entry is a different RCSB PDB archive entry. Parameter
variants or repeated systems are not counted. RCSB archive data are CC0-1.0.
The manifest records the URL, retrieval date, and SHA-256 for every source.

The generator is pinned to OpenMM 8.5.1 and PDBFixer 1.12.0. Structure
preparation runs on OpenMM's deterministic `Reference` platform, and randomized
atom placement uses a signed-safe 31-bit seed derived from SHA-256 of the entry
ID. An entry is accepted only when this exact preparation succeeds:

1. remove existing hydrogens;
2. replace supported non-standard residues and add missing atoms;
3. keep crystallographic water and remove other heterogens;
4. add hydrogens at pH 7.0;
5. create one `amber14-all.xml` + `amber14/tip3pfb.xml` system with `HBonds`
   constraints and rigid water;
6. create a `Reference` Context, set positions, run
   `applyConstraints(1e-6)`, and require every returned coordinate to be finite.

Six candidates failed this oracle before the first 100 successes. All six
failures and messages remain in the manifest. They are not silently excluded
after benchmark results are known.

This oracle means “the pinned OpenMM Reference constraint system accepts the
prepared positions.” It does not establish physical quality, force-field
appropriateness, biological validity, long-run stability, or therapeutic
meaning.

## Denominators

The valid-public false-positive denominator is exactly 100 systems. The
following never enter it:

- three authored controlled pass/warn/fail cases;
- authored raw offline smoke fixtures;
- six failed public preparations.

## Replay

The committed smoke path needs no network or OpenMM installation:

```sh
uv run constraintguard-benchmark smoke \
  --output benchmark-results/smoke
```

The full public replay is explicit:

```sh
uv run constraintguard-benchmark fetch

PYTHONPATH=src python -m constraintguard.benchmark.cli prepare

uv run constraintguard-benchmark run \
  --output benchmark-results/latest
```

`fetch` verifies pinned bytes and fails on upstream drift. `prepare` fails on
wrong OpenMM/PDBFixer versions. Run it inside an environment that provides the
versions pinned in the manifest. `run` writes JSON and Markdown even when public
entries fail, then returns non-zero unless the full 100-system corpus and speed
checks pass.

Rebuilding the committed manifest and its selection-failure record is a
separate, networked operation:

```sh
PYTHONPATH=src python scripts/build_public_corpus_manifest.py \
  --cache .constraintguard-corpus \
  --output fixtures/corpus/public-openmm-v0.json
```

## Limits

The selection is biased toward older, small PDBFixer regression candidates. It
is not representative of every modern protein, ligand, membrane, nucleic-acid,
or coarse-grained workflow. Only 18 of 100 systems contained a complete
constrained triangle; the other 82 still test parser and no-finding behavior,
but not the exact triangle classifier. A later corpus should broaden chemistry
and engine coverage without replacing or retroactively filtering this receipt.

The observed false-positive rate is 0/100. That passes the operational gate as
written, but it does not statistically establish that the population rate is
below 0.1%. With zero events in 100 trials, the one-sided 95% upper confidence
bound is about 2.95%. A much larger blind corpus is needed for that inference.
