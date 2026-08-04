# OpenMM in five minutes

Use ConstraintGuard after constructing `system`, `topology`, and `positions`, but before creating an
OpenMM `Context` or `Simulation`. A PDB alone is not enough: target constraints live in the serialized
System XML. The PDB only adds coordinates and readable atom identities.

## 1. Export one matched pair

Write both files from the same topology and particle order:

```python
from openmm import XmlSerializer
from openmm.app import PDBFile

with open("system.xml", "w", encoding="utf-8") as handle:
    handle.write(XmlSerializer.serialize(system))

with open("positions.pdb", "w", encoding="utf-8") as handle:
    PDBFile.writeFile(topology, positions, handle, keepIds=False)
```

`PDBFile.writeFile` writes atoms in topology order; `keepIds=False` asks OpenMM to generate valid
chain and residue IDs. The resulting atom serials are sequential, which ConstraintGuard requires.
ConstraintGuard still cannot prove that an arbitrary XML/PDB pair shares topology or provenance.
Omit the PDB for hydrogen-mass repartitioned, isotope-labelled, virtual-site, coarse-grained, or
otherwise ambiguous mappings.

OpenMM 8.5 API references: [`XmlSerializer.serialize`](https://docs.openmm.org/8.5.0/api-python/generated/openmm.openmm.XmlSerializer.html)
and [`PDBFile.writeFile`](https://docs.openmm.org/8.5.0/api-python/generated/openmm.app.pdbfile.PDBFile.html).

## 2. Run the browser check

Open <https://constraintguard.lyfar.com>, choose **OpenMM System XML (+ optional PDB)**, and select
`system.xml` plus `positions.pdb` in the same file dialog. Processing stays in the browser tab.

The browser runs the exact complete-triangle check and recognizes the supported hinge pattern. It
does not run OpenMM or the optional numerical hinge screen.

## 3. Run the full local check

From a source checkout:

```sh
uv sync
uv run constraintguard check openmm system.xml \
  --pdb positions.pdb \
  --engine-version 8.5.2 \
  --platform Reference \
  --tolerance 0.001 \
  --confirm-particle-order \
  --output report.diagnostic.json
```

The numerical profile supports only an OpenMM 8.5.2 System serialized by OpenMM 8.5.2 on the
`Reference` platform. Replace the tolerance with the simulation tolerance, and use
`--confirm-particle-order` only when the two files came from the same topology and particle order.
For any other OpenMM version, keep `--engine-version` truthful but omit `--platform`, `--tolerance`,
and `--confirm-particle-order`; the exact triangle and static hinge checks still run without the
numerical screen. The official container command is documented in [Distribution](distribution.md).

## 4. Read the result

| Presentation | Meaning |
| --- | --- |
| Exact failure, exit `20` | At least one covered target-distance triangle is impossible. |
| Warning, exit `10` | Exact degeneracy or a bounded OpenMM hinge review needs attention. |
| No covered violation found, exit `0` | At least one implemented check ran and emitted no finding. |
| No applicable checks, exit `0` | The input contained no complete constrained triangle or supported hinge. This is not a clean bill of health. |
| Input/internal error, exit `30`/`70` | No scientific conclusion was produced. |

A complete constrained triangle has three atoms with all three pair distances constrained. A
supported hinge is the four-particle, five-constraint pattern defined in
[ADR 0004](adr/0004-openmm-ccma-hinge-screen.md). Neither result validates the whole simulation,
force field, solver convergence, or biological meaning.

## 5. Continue only after review

If ConstraintGuard reports no exact failure, create the OpenMM Context through the application's
normal code path. OpenMM's [`Context`](https://docs.openmm.org/8.5.0/api-python/generated/openmm.openmm.Context.html)
remains the authoritative runtime boundary. ConstraintGuard is an earlier, bounded diagnostic, not
a replacement for OpenMM initialization or simulation tests.
