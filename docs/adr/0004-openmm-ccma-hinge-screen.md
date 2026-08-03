# ADR 0004: bounded OpenMM Reference CCMA hinge screen

Date: 2026-07-28
Status: accepted

## Context

OpenMM issue 3603 supplies a four-particle system with five distance
constraints. Its constraint graph is `K4` with one edge missing. The two
triangles can hinge around their common constrained edge. On the OpenMM 8.5.2
Reference platform, the supplied-state frozen-anchor first-update Jacobian can
have an eigenvalue magnitude greater than the local non-contraction reference
of one.

The graph alone is not enough to make that numerical statement. Masses,
coordinates, solver tolerance, platform, OpenMM version, and the Reference
inverse-matrix cutoff all affect the result.

## Decision

Add a versioned, warning-only screen for this one motif.

The static matcher accepts only a connected component containing exactly four
ordinary particles and five unique distance constraints, with one unconstrained
pair. A closing constraint, a larger connected component, duplicate constrained
pairs, virtual sites, or periodic geometry takes the system outside the
numerical contract. One or two HarmonicAngleForce terms that fill missing-pair
couplings preserve an explicit static warning but make the numerical screen
not evaluated.

Static detection without numerical context remains a warning. It never becomes
a pass.

The numerical screen runs only when all of these are true:

- OpenMM version is exactly 8.5.2;
- the serialized System root carries `openmmVersion="8.5.2"` and matches the
  declared version;
- platform is exactly `Reference`;
- the declared inverse-matrix element cutoff is exactly 0.02;
- PDB particle order is explicitly confirmed;
- all four masses are positive;
- PDB coordinates are supplied and agree with graph coordinates;
- no virtual sites or periodic-boundary geometry are present;
- initial maximum relative distance error is at most 1%;
- no HarmonicAngleForce term supplies either omitted coupling.

If the initial error is already within the declared tolerance, OpenMM performs
no correction sweep. The contextual check therefore emits no numerical
finding and exits successfully.

For eligible inputs, let supplied PDB coordinates be the frozen anchors `q0`.
For constraint `i=(a,b,d)`, define inverse masses `w`, anchor vector
`r0_i=q0_a-q0_b`, and the five-parameter correction basis:

`B[p,j] = +w[p] r0_j` at the left atom of constraint `j`,

`B[p,j] = -w[p] r0_j` at its right atom, and zero otherwise.

At parameters `lambda`, set `q(lambda)=q0+B lambda`, edge vector `r_i`,
residual `F_i=|r_i|^2-d_i^2`, projection `s_i=r_i dot r0_i`, and
`mu_i=1/[2(w_a+w_b)]`. The uncoupled Reference correction is

`c_i(lambda) = -mu_i F_i/s_i`.

Build the static CCMA matrix `M`, invert it, distance-scale every entry, and
apply the pinned Reference rule exactly:

`P_ij = (M^-1)_ij d_j/d_i` when its absolute value is greater than 0.02, and
zero otherwise.

The supplied-state frozen-anchor first-update parameter map is

`g(lambda)=lambda+P c(lambda)`.

Differentiate the quotient rather than replacing it with a direction-only
surrogate:

`dc_i/dlambda_j = -mu_i [(dF_i)s_i-F_i(ds_i)]/s_i^2`.

At the supplied state `lambda=0`, `J_g=I+P J_c`. A nonsymmetric real Schur
decomposition supplies the possibly complex eigenvalues and

`rho=max(abs(eigenvalue(J_g)))`.

The implementation validates every analytic Jacobian column against central
finite differences of the same first-sweep recurrence. It also records the
relative Schur reconstruction error. Either numerical check outside its bound
makes the result inconclusive.

Classification is deliberately buffered:

- `rho > 1.05`: `risk-signal`;
- `rho < 0.95`: `no-bounded-numerical-risk`;
- otherwise: `inconclusive-boundary`;
- Schur backward error above `1e-10` or finite-difference disagreement above
  `1e-6`: `inconclusive-numerical-validation`.

Every evaluated result remains a warning because the static motif is present.
`rho=1` is recorded only as the local non-contraction reference. A
`risk-signal` is a heuristic supplied-state local expansion signal, not a
convergence or failure certificate. A clear bounded screen likewise says
nothing conclusive about the full nonlinear floating-point trajectory.

Evidence records the component, constraints, missing edge, masses, coordinates
through input hashes, profile, tolerance, cutoff, included angles, static
matrix, thresholded preconditioner, raw correction, first-sweep Jacobian,
possibly complex eigenvalues, spectral radius, Schur error, finite-difference
error, and algorithm version.

The committed issue fixture is genuine OpenMM 8.5.2 `XmlSerializer` output.
`scripts/verify_openmm_852_fixture.py` deserializes it, checks masses and
constraints, and replays both the loose and issue tolerances on the Reference
platform. Missing or mismatched OpenMM 8.5.2 is a verification failure with
exit code 2; the release gate does not skip that replay.

## Consequences

- The issue 3603 fixture produces a reproducible local risk signal on the
  pinned Reference profile.
- CPU, Common, CUDA, OpenCL, and HIP are not covered.
- One or two filling angles fail closed because v0 does not model their CCMA
  coupling.
- The 0.02 preconditioner cutoff is applied before differentiating the actual
  first-sweep map.
- The checker offers no automatic repair and makes no general CCMA convergence
  claim.
