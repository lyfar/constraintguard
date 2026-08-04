# Failure taxonomy: public constraint and setup failures

This note classifies documented failures by whether an input-time checker could
detect them before simulation. It is a candidate map, not a statement of
ConstraintGuard coverage. The v0 implementation covers complete constrained
triangles and the bounded OpenMM issue 3603 profile described in ADR 0004.

## Detectability tiers

The table uses four categories:

- **EXACT**: an exact real-arithmetic predicate certifies a stated geometric
  condition. The certificate covers the named predicate and operands only.
- **STATIC**: a graph or parameter rule reads constraint topology, masses,
  angle or bond definitions, or missing constants without running dynamics.
- **HEURISTIC**: a tolerance policy emits a warning. A threshold is policy, not
  proof.
- **NOT**: the failure depends on runtime dynamics, hardware, precision, or the
  force-field energy landscape. An input-time checker cannot establish it.

Column `Excl.` gives the exclusion reason when detectability is NOT or HEURISTIC.

## Evidence table

Sources are primary (issue tracker / vendor docs / mailing list) unless marked
*(secondary)*. Dates are the report/publication date.

### OpenMM

| # | Failure (source) | URL | Date | Mechanism | Tier | Excl. reason |
|---|---|---|---|---|---|---|
| 1 | Complete constrained triangle with targets `1,1,3` | [`fixtures/PROVENANCE.md`](../../fixtures/PROVENANCE.md) | 2026-07 | Triangle inequality violated; the named complete triangle is infeasible | **EXACT** | certifies the named triangle predicate only |
| 2 | #3603 "Constraints blowing up" — cholesterol 5-constraint diamond; feasible but solver diverges below tol `1e-2` | https://github.com/openmm/openmm/issues/3603 | 2022-05-17 | Coupled-constraint topology numerically unstable in OpenMM's CCMA/SHAKE; LINCS solves it | **STATIC** + HEURISTIC | topology is statically identifiable (coupled ring); *whether* it diverges is tol-policy, flagged not certified |
| 3 | #132 "Constraints involving massless particles" — zero-mass atom inside a constraint raises exception | https://github.com/openmm/openmm/issues/132 | 2013-09-08 | Constraint references a massless particle | **STATIC** | — mass×constraint incidence check at load time |
| 4 | #4418 Rosetta→OpenMM `Particle position is NaN` from terminal-atom ordering (OXT/1H,2H,3H misplaced) | https://github.com/openmm/openmm/issues/4418 | 2024-01-30 | Malformed PDB atom ordering → bad rebuilt geometry | **STATIC** + HEURISTIC | atom-order/topology anomaly is static; resulting clash is heuristic |
| 5 | #4056 "Particle positions have not been set" | https://github.com/openmm/openmm/issues/4056 | 2023 | API/setup misuse: context created without positions | **STATIC** | — setup-completeness validation |
| 6 | #148 Degree↔radian conversion in AMOEBA with constraints yields wrong constrained length | https://github.com/openmm/openmm/issues/148 | early | Unit error produces an impossible constrained angle/length | **STATIC** | — unit/range sanity on constrained lengths & angles |
| 7 | #4587 `Particle coordinate is NaN` during NVT equilibration | https://github.com/openmm/openmm/issues/4587 | 2024-07 | Runtime dynamical blow-up during equilibration | **NOT** (initial clash HEURISTIC) | divergence is a trajectory property; only an initial steric clash is previewable |
| 8 | #4540 `Particle coordinate is nan` only when multiple GPUs used | https://github.com/openmm/openmm/issues/4540 | 2024-05 | Multi-GPU / mixed-precision numerical fault | **NOT** | hardware/parallelism-dependent, not in the input |
| 9 | #3828 `Particle position = nan` in CHARMM Drude-2109 (polarizable) | https://github.com/openmm/openmm/issues/3828 | 2022 | Drude/polarizable dynamics instability | **NOT** | emerges from polarizable dynamics, not static geometry |
| 10 | #2937 NaN "immediately after successful minimization" | https://github.com/openmm/openmm/issues/2937 | 2020 | Residual clash / constraint mismatch surviving minimization | **HEURISTIC** | previewable only as a clash/near-degenerate flag, not certified |

### LAMMPS

| # | Failure (source) | URL | Date | Mechanism | Tier | Excl. reason |
|---|---|---|---|---|---|---|
| 11 | SHAKE fails: water angles defined H-H-O instead of H-O-H | https://matsci.org/t/shake-does-not-accurately-identify-bonds-and-angles-causing-constraints-to-fail/47431 | 2023-03-11 | Wrong central atom in angle topology | **STATIC** | — angle-topology / central-atom check |
| 12 | "Shake clusters are connected" error | https://lammps.sandia.gov/threads/msg01002.html | archived | Two SHAKE clusters share atoms; ill-posed cluster graph | **STATIC** | — cluster connectivity graph analysis |
| 13 | "Could not find bond partners implied by fix shake" after `delete_bonds` without `special` reset | https://docs.lammps.org/fix_shake.html | current docs | Topology/weighting-list inconsistency | **STATIC** | — bond-partner incidence vs special-bonds list |
| 14 | fix shake with asymmetric bonds mis-constrains | https://lammps.sandia.gov/threads/msg58184.html | archived | Cluster geometry incompatible with SHAKE assumptions | **STATIC** + HEURISTIC | topology static; convergence tol heuristic |
| 15 | SHAKE cluster too large — central atom bonded to >3 partners unsupported | https://docs.lammps.org/fix_shake.html | current docs | Cluster exceeds solvable pattern (1 central + ≤3, or angle-constrained triple) | **STATIC** | — cluster-size/pattern check |

### GROMACS

| # | Failure (source) | URL | Date | Mechanism | Tier | Excl. reason |
|---|---|---|---|---|---|---|
| 16 | LINCS warning "relative constraint deviation after LINCS" → blow-up | https://manual.gromacs.org/2022-current/user-guide/run-time-errors.html | current docs | Atoms acquire large velocities; molecule blowing up | **NOT** (initial clash HEURISTIC) | a runtime velocity/energy property, not static |
| 17 | "1-4 not within cutoff" — 1-4 pair separated beyond cutoff | https://manual.gromacs.org/2022-current/user-guide/run-time-errors.html | current docs | Downstream symptom of the same blow-up | **NOT** | trajectory-dependent |
| 18 | LINCS warning during energy minimization (bad initial geometry) | https://gromacs.bioexcel.eu/t/lincs-warning-during-energy-minimizations/5404 | forum *(secondary)* | Overlapping/strained initial coordinates | **HEURISTIC** | steric-clash flag, tolerance policy not proof |
| 19 | SETTLE requires exact rigid-water internal geometry; mismatched water model geometry fails | https://manual.gromacs.org/current/reference-manual/algorithms/constraint-algorithms.html | current docs | Constrained internal geometry inconsistent with SETTLE's fixed triangle | **EXACT** + STATIC | exact check on the rigid-water triangle; parameter check on model consistency |

### RDKit / OpenFF (distance geometry & interop)

| # | Failure (source) | URL | Date | Mechanism | Tier | Excl. reason |
|---|---|---|---|---|---|---|
| 20 | Conformer embedding `INITIAL_COORDS` failure — distance-bounds matrix infeasible | https://greglandrum.github.io/rdkit-blog/posts/2023-05-17-understanding-confgen-errors.html | 2023-05-17 | Distance-geometry bounds have no Euclidean realization | **EXACT** | — this is exactly the distance-geometry feasibility predicate; certifies the stated bounds only |
| 21 | Embedding `FINAL_CHIRAL_BOUNDS` — chiral neighbourhood violates distance constraints | (same blog) | 2023-05-17 | Chirality + distance bounds mutually inconsistent | **STATIC** + HEURISTIC | incidence of chiral tag vs bounds is static; realizability margin heuristic |
| 22 | "Found a structure RDKit cannot embed" | https://github.com/rdkit/rdkit/issues/2165 | 2019 | Over-constrained ring/cage distance system | **EXACT** | — distance-geometry infeasibility of the stated bounds |
| 23 | Embedding `CHECK_TETRAHEDRAL_CENTERS` — volume around a tetrahedral centre too small / outside neighbour hull | (same blog) | 2023-05-17 | Local geometric infeasibility at a stereocentre | **STATIC** + HEURISTIC | static incidence; realizability is tolerance-scored |
| 24 | OpenFF Interchange: OpenMM system with constrained bonds → bonds lack force constants → GROMACS export crashes | https://docs.openforcefield.org/projects/interchange/en/v0.4.0rc1/using/edges.html | v0.4.0rc1 docs | Constraint present but required `k` missing for target engine | **STATIC** | — parameter-completeness check per export target |
| 25 | OpenFF Interchange: virtual-site positions desync between `topology` and `Interchange` | (same "sharp edges") | v0.4.0rc1 docs | Virtual sites absent from one representation | **STATIC** | — cross-representation virtual-site reconciliation |

## Tally

| Tier | Count | Share |
|---|---|---|
| EXACT (certificate) | 4 (#1, #19, #20, #22) | ~16% |
| STATIC (graph/param) | 11 (#3,4,5,6,11,12,13,14,15,24,25) | ~44% |
| HEURISTIC-only (tol/clash) | 2 (#10, #18); several as secondary component | ~8% |
| NOT pre-detectable | 5 (#7, #8, #9, #16, #17; four mechanisms) | ~20% |
| Mixed EXACT/STATIC + HEURISTIC | #2, #4, #14, #19, #21, #23 | overlap |

## Interpretation

The entries were selected to explore failure mechanisms. They are not a random
sample, and overlapping categories make the percentages descriptive. Do not use
the tally as a recall estimate.

Rows 20 and 22 concern broad distance-geometry realizability. The v0
complete-triangle predicate does not cover those full problems. Rows marked
`STATIC` name possible future checks, not implemented checks. Runtime blow-ups,
hardware effects, and polarizable dynamics remain outside input-time coverage.

Any new check derived from this table needs a versioned applicability contract,
redistributable fixtures, and an oracle fixed before implementation tuning.
