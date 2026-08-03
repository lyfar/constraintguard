# Chemist graph demo

Three small graphs exercise the frozen `constraintguard-graph-v0` contract:

| Artifact | Engine input | Exact core expectation |
|---|---|---|
| `valid-lammps.graph.json` | bounded `lammps-constraint-fixture-v0` | pass; no complete constrained triangle |
| `degenerate-openmm.graph.json` | OpenMM System XML + one-model PDB | warning; exact equality forces collinearity |
| `impossible-openmm.graph.json` | OpenMM System XML + one-model PDB | fail; exact triangle inequality violation |

## Rebuild through the supported CLI

From the repository root:

```sh
uv run constraintguard ingest lammps-fixture \
  fixtures/lammps/two-bond-real.constraint.json \
  fixtures/demo/chemist/valid-lammps.graph.json

uv run constraintguard ingest openmm-xml \
  fixtures/openmm/degenerate-linear.system.xml \
  fixtures/demo/chemist/degenerate-openmm.graph.json \
  --engine-version 8.5.2 \
  --pdb fixtures/openmm/degenerate-linear.pdb

uv run constraintguard ingest openmm-xml \
  fixtures/openmm/impossible-triangle.system.xml \
  fixtures/demo/chemist/impossible-openmm.graph.json \
  --engine-version 8.5.2 \
  --pdb fixtures/openmm/impossible-triangle.pdb
```

Validate each output with:

```sh
uv run constraintguard validate graph fixtures/demo/chemist/valid-lammps.graph.json
uv run constraintguard validate graph fixtures/demo/chemist/degenerate-openmm.graph.json
uv run constraintguard validate graph fixtures/demo/chemist/impossible-openmm.graph.json
```

OpenMM XML without `--pdb` is supported for graph normalization, but the
current exact diagnostic output contract requires atom positions. The PDB
reader intentionally supports one ASCII model, `ATOM`/`HETATM` records,
fixed-column coordinates, and explicit element columns only. The LAMMPS reader
supports only `lammps-constraint-fixture-v0`; it is not a LAMMPS input parser.

## Hash and license manifest

All authored inputs and demo outputs are CC0-1.0 under `fixtures/LICENSE`
(`sha256:7b165915bd1facd77f79315f082d307c364e89d7903c03b2a7886defda8bada8`).

| File | SHA-256 |
|---|---|
| `fixtures/lammps/two-bond-real.constraint.json` | `4dcc2fc526998236b818827d88d86145e27ea312c0aff36281d2079ebb8f45bb` |
| `fixtures/openmm/degenerate-linear.system.xml` | `51d251757740a3ebe900c36d0b8253be901a42e7576b2c5927e50b133637fdc9` |
| `fixtures/openmm/degenerate-linear.pdb` | `6f3d5f99287eae401b43b2930f5ae0a4cef2b2961041e9a3cc6dbd8ee8cd7032` |
| `fixtures/openmm/impossible-triangle.system.xml` | `b58849348b4257c96c703ba5c98ebae59eb35a795fa445a1b25bc2fce8057c09` |
| `fixtures/openmm/impossible-triangle.pdb` | `d199feed69115f1d88beee09f172fc059c2fa324c57d7853a21e645a80a8453f` |
| `fixtures/demo/chemist/valid-lammps.graph.json` | `f683d053b256a05223d46145c71ca4edb992232891fbb9a7bbf7627886ebcb99` |
| `fixtures/demo/chemist/degenerate-openmm.graph.json` | `350ce5ab219946fc75ba982a4088c919b271e83b953b046533c02cc5f759139f` |
| `fixtures/demo/chemist/impossible-openmm.graph.json` | `4ee990eb740215f27188d07075a337ea26d0266e6f16a143982d2e9db17872a9` |

For OpenMM XML + PDB, the graph `source.sha256` hashes the domain-separated
bytes `OpenMM System XML\0<xml>\0PDB\0<pdb>`. This binds both exact inputs
without claiming either file alone produced the normalized graph.
