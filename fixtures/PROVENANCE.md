# Adapter fixture provenance

All files in `fixtures/openmm/` and `fixtures/lammps/` are small,
ConstraintGuard-authored reproductions released under CC0-1.0. They contain no
copied simulation-engine source.

| Fixture | Evidence | Classification boundary |
|---|---|---|
| `openmm/impossible-triangle.system.xml` | ConstraintGuard-authored minimal input informed by [OpenMM source at `e91a4d9`](https://github.com/openmm/openmm/tree/e91a4d9e5a21bcefdbd9468df7a6d296788108b5) | Exact target distances are impossible. The fixture does not certify an OpenMM implementation. |
| `openmm/impossible-triangle.pdb` | ConstraintGuard-authored coordinates paired with the impossible target XML | Coordinates make the graph renderable; the exact finding uses target distances, not these starting coordinates. |
| `openmm/degenerate-linear.system.xml` + `.pdb` | ConstraintGuard-authored equality-boundary fixture | Exact target distances force collinearity. This is a warning boundary, not numerical solver evidence. |
| `openmm/issue-3603.system.xml` + `.pdb` | ConstraintGuard-authored replay of the numeric test parameters in [OpenMM issue 3603](https://github.com/openmm/openmm/issues/3603); full record below | Target graph is feasible. The bounded warning is numerical evidence, not an exact-feasibility finding. |
| `lammps/two-bond-real.constraint.json` | ConstraintGuard-authored parser fixture; engine version string pins official LAMMPS commit [`d3b14f6`](https://github.com/lammps/lammps/tree/d3b14f6c495268dd3ee102aee36e82b31d5a93f4) | Exercises the bounded physical-unit fixture grammar only. It does not parse or reproduce general LAMMPS input, angle constraints, or solver behavior. |
| `corpus/smoke/feasible-triangle.system.xml` + `.pdb` | ConstraintGuard-authored CC0-1.0 offline smoke fixture | Complete exact triangle is feasible. Controlled smoke never counts as a valid public system. |

`fixtures/corpus/public-openmm-v0.json` contains only source metadata and
SHA-256 hashes for 100 independent RCSB PDB entries. RCSB PDB archive data are
CC0-1.0 under <https://www.rcsb.org/pages/usage-policy>. Raw and generated
structures remain in the ignored local corpus cache; they are not committed.
The pinned PDBFixer candidate-list revision, preparation recipe, and all
selection failures are recorded in the manifest. Randomized atom placement is
seeded deterministically from the entry ID.

Reduced Lennard-Jones distance has no universal nanometer scale. The bounded
adapter rejects scale-free `units lj` input instead of assigning a physical
length.

## OpenMM issue 3603 replay

### Source record

- Source author: Justin MacCallum (`jlmaccal`).
- Public record: [OpenMM issue 3603](https://github.com/openmm/openmm/issues/3603),
  GitHub REST ID `1239041647`, GraphQL node ID `I_kwDOAJtOjM5J2kZv`.
- Published: `2022-05-17T19:00:18Z`.
- Retrieved: `2026-08-04`.
- Body revision: GitHub reported `lastEditedAt: null` and zero body edit records
  on the retrieval date. GitHub does not expose an immutable URL for an issue
  body revision, so the stable IDs and no-edit state above identify the record.
- Attachments: none. The issue body contains an inline Python reproducer.
- Runtime revision: OpenMM tag `8.5.2` resolves to immutable commit
  [`36a30cb`](https://github.com/openmm/openmm/tree/36a30cbca54e727b216b606f3c011b67201eb8b4).

The issue body has no per-post license statement. ConstraintGuard does not copy
its prose or Python source. The replay cites the issue for four particle masses,
five target distances, and four starting coordinate triples. ConstraintGuard
claims CC0-1.0 only for the XML and PDB files that its maintainer authored.

### Transformation and authorship

- `issue-3603.system.xml`: the ConstraintGuard maintainer encoded the four
  particles and five constraints, then serialized the system with OpenMM 8.5.2
  `XmlSerializer`. The serializer added its version marker and the default box
  vectors. The fixture contains no integrator or copied OpenMM source code.
- `issue-3603.pdb`: the ConstraintGuard maintainer preserved issue particle
  order, multiplied the four nanometer coordinate triples by 10 for PDB
  angstrom fields, assigned synthetic `X1` through `X4` atom names, and added a
  provenance remark.
- `scripts/verify_openmm_852_fixture.py` deserializes both files and replays the
  pinned `Reference` profile. It verifies the artifacts; it is not their source.

| Project-authored file | SHA-256 | File license |
| --- | --- | --- |
| `openmm/issue-3603.system.xml` | `7e35738c3f30415e4412e4ee557785239b3e30114a8d7e1d937e67d5b9b883fd` | CC0-1.0 |
| `openmm/issue-3603.pdb` | `a2c73ff159c1a8fab374e7e186480e2f6189cbc8610bd14a17744b765cfcacaf` | CC0-1.0 |
