# Local preflight CLI

ConstraintGuard's supported command joins the existing Python OpenMM adapter to
the existing exact Rust core. It performs no hosted computation and implements
no diagnostic mathematics in Python.

## One OpenMM system

```sh
uv run constraintguard check openmm system.xml \
  --pdb positions.pdb \
  --engine-version 8.5.2 \
  --output report.diagnostic.json
```

The PDB is optional. Without it, exact target-distance checks still run, but
the diagnostic uses a display-only layout. The supplied engine version, raw
input hash, real run ID, timestamp and native core version are retained in the
diagnostic. The output must be a separate file: direct, symlink, hardlink,
Unicode-normalized and case-insensitive aliases of the System XML or PDB are
rejected before publication.

The local source checkout asks Cargo to refresh
`target/release/constraintguard-cli` on every invocation; an up-to-date build is
a Cargo no-op. A caller-owned native binary can be selected with
`--native-binary PATH` or `CONSTRAINTGUARD_NATIVE=PATH`.

## Output streams

For a completed scientific check, stdout remains exactly the requested
diagnostic artifact path followed by a newline. A concise human status is
written separately to stderr:

```text
NO COVERED VIOLATION FOUND: 0 findings
WARNING - REVIEW REQUIRED: 1 finding
EXACT FAILURE: 1 finding
```

When all four diagnostic coverage counters are zero, the diagnostic JSON still
has status `pass` and the command still exits `0`, but stderr instead says:

```text
NO APPLICABLE CHECKS: 0 findings
```

For a completed batch, stdout is exactly the `summary.json` path. Stderr is one
human line with item and finding counts, or `NO APPLICABLE CHECKS` when the
batch exits `0` with zero aggregate applicability. A batch may complete and
publish a summary even when individual items have input or internal errors;
those errors are represented by versioned per-item JSON files.

A command-level input or internal error publishes no artifact path on stdout.
Stderr is a single compact JSON object with no human prefix or suffix:

```json
{"kind":"input_error","message":"...","schema_version":"constraintguard-cli-error-v0"}
```

## Stable exit codes

| Code | Meaning | Diagnostic written |
| ---: | --- | --- |
| `0` | no covered violation found; inspect the reported coverage counts | yes |
| `10` | warning: exact degeneracy or OpenMM hinge review | yes |
| `20` | exact infeasibility finding | yes |
| `30` | invalid, missing or unsupported input | no for a single check; error JSON in batch |
| `70` | local tool/internal failure | no for a single check; error JSON in batch where possible |

Warnings and findings are scientific outcomes, not crashes. A CI job that
allows warnings but blocks exact failures can use:

```sh
set +e
uv run constraintguard check openmm system.xml \
  --engine-version 8.5.2 \
  --output report.json
code=$?
set -e
test "$code" -eq 0 -o "$code" -eq 10
```

## Manifest batch

```sh
uv run constraintguard batch manifest examples/openmm-demo-batch.json \
  --output-dir benchmark-results/demo-batch
```

The example deliberately contains pass, warning and failure cases, so it exits
`20`. A manifest is strict JSON:

```json
{
  "schema_version": "constraintguard-openmm-batch-v0",
  "items": [
    {
      "id": "system-001",
      "system": "inputs/system-001.system.xml",
      "pdb": "inputs/system-001.pdb",
      "engine_version": "8.5.2",
      "platform": "Reference",
      "tolerance": "0.001",
      "particle_order_confirmed": true
    }
  ]
}
```

Paths are resolved relative to the manifest. `pdb` is optional. IDs must be
filename-safe ASCII identifiers and unique after case folding. `platform`,
`tolerance`, and `particle_order_confirmed` are optional schema fields. If any
numerical-context field is enabled, runtime validation requires the complete
set: PDB, platform, tolerance, and explicit particle-order confirmation.

Every accepted item is attempted. The output directory receives:

```text
summary.json
items/<id>.diagnostic.json
items/<id>.error.json
```

`summary.json` records every outcome, status counts, bounded coverage counts,
overall exit code, input paths, the native-binary SHA-256 and the scientific
limitations. Each item records `finding_count`; it is `null`, together with
coverage, for input/internal errors. Batch coverage totals include successful
diagnostics only. Input errors never become scientific findings. The output
directory must be new or empty; a retry uses a new directory instead of mixing
current reports with stale files.

## Batch output contracts

Generated batch artifacts are validated before atomic publication:

- `contracts/batch-summary.schema.json` requires schema version
  `constraintguard-batch-summary-v0`, batch/source/tool metadata, exact status
  counts, aggregate coverage, overall exit code, every item outcome, and the
  limitations list.
- `contracts/item-error.schema.json` requires schema version
  `constraintguard-item-error-v0`, item identity and source paths, engine
  version, error kind (`input_error` or `internal_error`), and a non-empty
  message.

The bundled validator can check exported artifacts directly while preserving
the artifact path on stdout:

```sh
uv run constraintguard validate batch-summary reports/summary.json
uv run constraintguard validate item-error reports/items/system-001.error.json
```

## Directory batch

```sh
uv run constraintguard batch directory raw-systems/ \
  --engine-version 8.5.2 \
  --output-dir benchmark-results/raw-systems
```

Directory mode recursively discovers `*.xml`. It pairs `name.system.xml` or
`name.xml` with an optional same-directory `name.pdb` or `name.ent`. Ambiguous
PDB/ENT pairs and case-folded ID collisions fail before analysis. The output
directory must be outside the discovered input tree.

## Scientific boundary

The current exact check covers complete three-vertex constraint subgraphs.
“No covered violation found” means only that the counted bounded checks emitted
no violation. It does not certify OpenMM, force-field correctness, numerical
stability, biological validity or any therapeutic conclusion. General LAMMPS
input remains unsupported; the existing LAMMPS command accepts only
`lammps-constraint-fixture-v0`.
