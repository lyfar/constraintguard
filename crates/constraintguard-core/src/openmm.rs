//! Bounded OpenMM CCMA preflight for one isolated four-particle hinge motif.
//!
//! This module does not predict general solver convergence.  It recognizes an
//! isolated `K4`-minus-one-edge constraint component and, only under a pinned
//! OpenMM profile with supplied coordinates and masses, evaluates the local
//! supplied-state frozen-anchor first-update parameter Jacobian described in ADR 0004.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::json;

use crate::{
    Constraint, ConstraintGraph, ExactDecimal,
    diagnostic::{Finding, Remediation},
};

mod context;
mod linalg;
mod numerical;
use context::validate_context;
pub use context::{
    OpenMmAnalysisContext, OpenMmAnalysisInput, OpenMmHarmonicAngle, OpenMmInputHashes,
    OpenMmParticle, OpenMmPosition, OpenMmProfile,
};
use linalg::{norm, sub};
use numerical::{NumericalEvidence, numerical_evidence};

const SIZE: usize = 5;
const ALGORITHM_VERSION: &str = "openmm-reference-supplied-state-first-update-jacobian-v0";
const PINNED_OPENMM_VERSION: &str = "8.5.2";
const PINNED_ELEMENT_CUTOFF: f64 = 0.02;
const STARTING_ERROR_LIMIT: f64 = 0.01;
const SAFE_RHO: f64 = 0.95;
const RISK_RHO: f64 = 1.05;
const BACKWARD_ERROR_LIMIT: f64 = 1e-10;

type Matrix = [[f64; SIZE]; SIZE];
type Vector = [f64; SIZE];

#[derive(Clone)]
struct Motif<'a> {
    atom_ids: [u64; 4],
    constraints: [&'a Constraint; SIZE],
    missing_pair: (u64, u64),
}

enum ScreenOutcome {
    NotEvaluated(String),
    Skip,
    Evaluated(Box<NumericalEvidence>),
}

#[derive(Default)]
pub(crate) struct CcmaCoverage {
    pub bounded_hinge_components_recognized: usize,
    pub numerical_screens_evaluated: usize,
    pub static_warnings: usize,
}

pub(crate) struct CcmaAnalysis {
    pub findings: Vec<Finding>,
    pub coverage: CcmaCoverage,
}

pub(crate) fn ccma_analysis(
    graph: &ConstraintGraph,
    context: Option<&OpenMmAnalysisContext>,
) -> Result<CcmaAnalysis, String> {
    if !graph.source.engine.eq_ignore_ascii_case("openmm") {
        return Ok(CcmaAnalysis {
            findings: Vec::new(),
            coverage: CcmaCoverage::default(),
        });
    }
    if let Some(context) = context {
        validate_context(graph, context)?;
    }

    let motifs = isolated_hinge_motifs(graph);
    let mut findings = Vec::new();
    let mut coverage = CcmaCoverage {
        bounded_hinge_components_recognized: motifs.len(),
        ..CcmaCoverage::default()
    };
    for motif in motifs {
        let filling_angles = context.map_or(0, |value| filling_angle_count(value, &motif));
        let screen = match (context, filling_angles) {
            (Some(_), 1) => ScreenOutcome::NotEvaluated(
                "One missing-edge HarmonicAngleForce coupling is present; this v0 numerical \
                 screen does not model the resulting partial CCMA coupling."
                    .into(),
            ),
            (Some(_), 2) => ScreenOutcome::NotEvaluated(
                "Two missing-edge HarmonicAngleForce couplings are present; the distance-only \
                 v0 numerical screen does not model the resulting CCMA matrix."
                    .into(),
            ),
            (Some(value), _) => screen_motif(graph, value, &motif),
            (None, _) => ScreenOutcome::NotEvaluated(
                "No versioned OpenMM analysis context was supplied.".into(),
            ),
        };
        match &screen {
            ScreenOutcome::NotEvaluated(_) => coverage.static_warnings += 1,
            ScreenOutcome::Skip | ScreenOutcome::Evaluated(_) => {
                coverage.numerical_screens_evaluated += 1;
            }
        }
        if !matches!(screen, ScreenOutcome::Skip) {
            findings.push(make_finding(context, &motif, screen));
        }
    }
    Ok(CcmaAnalysis { findings, coverage })
}

fn isolated_hinge_motifs(graph: &ConstraintGraph) -> Vec<Motif<'_>> {
    let mut adjacency: BTreeMap<u64, BTreeSet<u64>> = BTreeMap::new();
    let mut by_pair: BTreeMap<(u64, u64), &Constraint> = BTreeMap::new();
    let mut duplicate_pairs = BTreeSet::new();
    for constraint in &graph.constraints {
        let pair = pair(constraint.atom_ids[0], constraint.atom_ids[1]);
        adjacency.entry(pair.0).or_default().insert(pair.1);
        adjacency.entry(pair.1).or_default().insert(pair.0);
        if by_pair.insert(pair, constraint).is_some() {
            duplicate_pairs.insert(pair);
        }
    }

    let mut visited = BTreeSet::new();
    let mut motifs = Vec::new();
    for &start in adjacency.keys() {
        if !visited.insert(start) {
            continue;
        }
        let mut stack = vec![start];
        let mut component = BTreeSet::from([start]);
        while let Some(atom) = stack.pop() {
            for &neighbor in &adjacency[&atom] {
                if visited.insert(neighbor) {
                    component.insert(neighbor);
                    stack.push(neighbor);
                }
            }
        }
        if component.len() != 4 {
            continue;
        }
        if duplicate_pairs
            .iter()
            .any(|(left, right)| component.contains(left) && component.contains(right))
        {
            continue;
        }
        let atom_ids: [u64; 4] = component
            .into_iter()
            .collect::<Vec<_>>()
            .try_into()
            .unwrap();
        let mut component_edges = Vec::new();
        let mut missing = None;
        for left in 0..4 {
            for right in (left + 1)..4 {
                match by_pair.get(&(atom_ids[left], atom_ids[right])) {
                    Some(constraint) => component_edges.push(*constraint),
                    None if missing.is_none() => {
                        missing = Some((atom_ids[left], atom_ids[right]));
                    }
                    None => {
                        missing = None;
                        component_edges.clear();
                        break;
                    }
                }
            }
        }
        if component_edges.len() == SIZE
            && let Some(missing_pair) = missing
        {
            component_edges
                .sort_by_key(|constraint| pair(constraint.atom_ids[0], constraint.atom_ids[1]));
            let constraints: [&Constraint; SIZE] = component_edges.try_into().unwrap();
            motifs.push(Motif {
                atom_ids,
                constraints,
                missing_pair,
            });
        }
    }
    motifs
}

fn filling_angle_count(context: &OpenMmAnalysisContext, motif: &Motif<'_>) -> usize {
    let common_neighbors = motif
        .atom_ids
        .iter()
        .copied()
        .filter(|atom| *atom != motif.missing_pair.0 && *atom != motif.missing_pair.1)
        .collect::<BTreeSet<_>>();
    common_neighbors
        .iter()
        .filter(|center| {
            context.harmonic_angles.iter().any(|angle| {
                pair(angle.atom_ids[0], angle.atom_ids[2]) == motif.missing_pair
                    && angle.atom_ids[1] == **center
            })
        })
        .count()
}

fn screen_motif(
    graph: &ConstraintGraph,
    context: &OpenMmAnalysisContext,
    motif: &Motif<'_>,
) -> ScreenOutcome {
    if context.profile.openmm_version != PINNED_OPENMM_VERSION {
        return not_evaluated("Only OpenMM 8.5.2 is supported by this bounded screen.");
    }
    if context.profile.platform != "Reference" {
        return not_evaluated("Only the OpenMM Reference platform profile is supported.");
    }
    let tolerance = match positive_finite(&context.profile.tolerance) {
        Some(value) if value < 1.0 => value,
        _ => return not_evaluated("The declared OpenMM tolerance is invalid."),
    };
    let cutoff = match nonnegative_finite(&context.profile.inverse_matrix_element_cutoff) {
        Some(value) => value,
        None => return not_evaluated("The declared inverse-matrix cutoff is invalid."),
    };
    if (cutoff - PINNED_ELEMENT_CUTOFF).abs() > f64::EPSILON {
        return not_evaluated(
            "Only the pinned OpenMM 8.5.2 inverse-matrix cutoff 0.02 is supported.",
        );
    }
    if context.coordinate_mapping != "declared-particle-order" {
        return not_evaluated("PDB-to-System particle order was not explicitly declared.");
    }
    if context.virtual_site_count != 0 {
        return not_evaluated("Virtual sites are outside this distance-only screen.");
    }
    if context.uses_periodic_boundary_conditions {
        return not_evaluated("Periodic-boundary geometry is outside this local screen.");
    }

    let masses = match component_masses(context, motif) {
        Ok(value) => value,
        Err(reason) => return not_evaluated(reason),
    };
    let positions = match component_positions(graph, context, motif) {
        Ok(value) => value,
        Err(reason) => return not_evaluated(reason),
    };
    let distances = match motif_distances(motif) {
        Ok(value) => value,
        Err(reason) => return not_evaluated(reason),
    };
    let initial_error = max_relative_error(&positions, &distances);
    if !initial_error.is_finite() || initial_error > STARTING_ERROR_LIMIT {
        return not_evaluated(
            "Starting constrained-distance error exceeds the bounded 1% linearization window.",
        );
    }
    if initial_error <= tolerance {
        return ScreenOutcome::Skip;
    }
    match numerical_evidence(&masses, &positions, &distances) {
        Ok(mut evidence) => {
            evidence.initial_max_relative_error = initial_error;
            ScreenOutcome::Evaluated(Box::new(evidence))
        }
        Err(reason) => not_evaluated(reason),
    }
}

fn not_evaluated(reason: impl Into<String>) -> ScreenOutcome {
    ScreenOutcome::NotEvaluated(reason.into())
}

fn component_masses(
    context: &OpenMmAnalysisContext,
    motif: &Motif<'_>,
) -> Result<[f64; 4], String> {
    let by_id = context
        .particles
        .iter()
        .map(|particle| (particle.atom_id, particle.mass_dalton.as_str()))
        .collect::<BTreeMap<_, _>>();
    let mut masses = [0.0; 4];
    for (index, atom_id) in motif.atom_ids.iter().enumerate() {
        masses[index] = by_id
            .get(atom_id)
            .and_then(|value| positive_finite(value))
            .ok_or_else(|| {
                format!("Atom {atom_id} has no positive finite mass in the analysis context.")
            })?;
    }
    Ok(masses)
}

fn component_positions(
    graph: &ConstraintGraph,
    context: &OpenMmAnalysisContext,
    motif: &Motif<'_>,
) -> Result<[[f64; 3]; 4], String> {
    let by_id = context
        .positions
        .iter()
        .map(|position| (position.atom_id, position.position_nm))
        .collect::<BTreeMap<_, _>>();
    let graph_positions = graph
        .atoms
        .iter()
        .map(|atom| (atom.id, atom.position_nm))
        .collect::<BTreeMap<_, _>>();
    let mut positions = [[0.0; 3]; 4];
    for (index, atom_id) in motif.atom_ids.iter().enumerate() {
        let position = by_id
            .get(atom_id)
            .copied()
            .ok_or_else(|| format!("Atom {atom_id} has no supplied PDB position."))?;
        if position.iter().any(|value| !value.is_finite()) {
            return Err(format!("Atom {atom_id} has a non-finite PDB position."));
        }
        if let Some(Some(graph_position)) = graph_positions.get(atom_id)
            && graph_position
                .iter()
                .zip(position)
                .any(|(left, right)| (*left - right).abs() > 1e-12)
        {
            return Err(format!(
                "Atom {atom_id} position differs between the graph and OpenMM context."
            ));
        }
        positions[index] = position;
    }
    Ok(positions)
}

fn motif_distances(motif: &Motif<'_>) -> Result<[([usize; 2], f64); SIZE], String> {
    let index = motif
        .atom_ids
        .iter()
        .enumerate()
        .map(|(index, atom)| (*atom, index))
        .collect::<BTreeMap<_, _>>();
    let mut result = [([0, 0], 0.0); SIZE];
    for (slot, constraint) in motif.constraints.iter().enumerate() {
        let distance = constraint
            .normalized_nm
            .parse::<ExactDecimal>()
            .ok()
            .and_then(|value| value.to_f64())
            .filter(|value| value.is_finite() && *value > 0.0)
            .ok_or_else(|| {
                format!(
                    "Constraint {} has no finite positive distance.",
                    constraint.id
                )
            })?;
        result[slot] = (
            [
                *index.get(&constraint.atom_ids[0]).unwrap(),
                *index.get(&constraint.atom_ids[1]).unwrap(),
            ],
            distance,
        );
    }
    Ok(result)
}

fn max_relative_error(positions: &[[f64; 3]; 4], constraints: &[([usize; 2], f64); SIZE]) -> f64 {
    constraints.iter().fold(0.0, |maximum, (atoms, target)| {
        let actual = norm(sub(positions[atoms[0]], positions[atoms[1]]));
        maximum.max((actual / target - 1.0).abs())
    })
}

fn make_finding(
    context: Option<&OpenMmAnalysisContext>,
    motif: &Motif<'_>,
    screen: ScreenOutcome,
) -> Finding {
    let constraint_ids = motif
        .constraints
        .iter()
        .map(|constraint| constraint.id.clone())
        .collect::<Vec<_>>();
    let mut evidence = json!({
        "predicate": "bounded isolated OpenMM CCMA K4-minus-edge supplied-state frozen-anchor first-update Jacobian",
        "result": "numerical-screen-not-evaluated",
        "interpretation": "heuristic local expansion signal; not a convergence or failure certificate",
        "algorithm_version": ALGORITHM_VERSION,
        "component_atom_ids": motif.atom_ids,
        "component_constraint_ids": constraint_ids,
        "missing_edge_atom_ids": [motif.missing_pair.0, motif.missing_pair.1],
        "local_non_contraction_reference": 1.0,
        "clear_cutoff": SAFE_RHO,
        "risk_cutoff": RISK_RHO,
    });
    let (kind, title, explanation) = match screen {
        ScreenOutcome::NotEvaluated(reason) => {
            evidence["reason"] = json!(reason);
            (
                "openmm_hinge_review",
                "OpenMM CCMA hinge motif needs numerical review",
                "An isolated four-particle, five-constraint hinge motif was found; the bounded \
                 numerical screen was not evaluated."
                    .to_string(),
            )
        }
        ScreenOutcome::Skip => unreachable!("within-tolerance motifs are filtered before output"),
        ScreenOutcome::Evaluated(numerical) => {
            let result = if numerical.schur_backward_error > BACKWARD_ERROR_LIMIT
                || numerical.finite_difference_max_abs_error > 1e-6
            {
                "inconclusive-numerical-validation"
            } else if numerical.spectral_radius > RISK_RHO {
                "risk-signal"
            } else if numerical.spectral_radius < SAFE_RHO {
                "no-bounded-numerical-risk"
            } else {
                "inconclusive-boundary"
            };
            evidence["result"] = json!(result);
            evidence["initial_max_relative_error"] = json!(numerical.initial_max_relative_error);
            evidence["spectral_radius"] = json!(numerical.spectral_radius);
            evidence["dominant_jacobian_eigenvalue"] = json!(numerical.dominant_eigenvalue);
            evidence["jacobian_eigenvalues"] = json!(numerical.eigenvalues);
            evidence["schur_backward_error"] = json!(numerical.schur_backward_error);
            evidence["finite_difference_max_abs_error"] =
                json!(numerical.finite_difference_max_abs_error);
            evidence["finite_difference_step"] = json!(numerical.finite_difference_step);
            evidence["static_coupling_matrix"] = json!(numerical.static_matrix);
            evidence["thresholded_reference_preconditioner"] = json!(numerical.preconditioner);
            evidence["cutoff_zeroed_entry_count"] = json!(numerical.cutoff_zeroed_entry_count);
            evidence["raw_correction_at_supplied_positions"] = json!(numerical.raw_correction);
            evidence["first_sweep_parameter_jacobian"] = json!(numerical.jacobian);
            if result == "risk-signal" {
                (
                    "numerical_instability",
                    "Supplied-state OpenMM Reference Jacobian expansion signal",
                    format!(
                        "Under the declared OpenMM 8.5.2 Reference profile, the local \
                         supplied-state frozen-anchor first-update parameter Jacobian has \
                         spectral radius {:.12}. This is a heuristic local expansion signal, \
                         not a convergence or failure certificate.",
                        numerical.spectral_radius
                    ),
                )
            } else {
                (
                    "openmm_hinge_review",
                    "OpenMM CCMA hinge motif reviewed",
                    "The isolated hinge motif was evaluated by the bounded supplied-state \
                     frozen-anchor Reference first-update Jacobian screen. The static motif \
                     remains visible for review."
                        .to_string(),
                )
            }
        }
    };
    if let Some(context) = context {
        evidence["profile"] = json!(context.profile);
        evidence["input_hashes"] = json!(context.input_hashes);
        evidence["masses_dalton"] = json!(context.particles);
        evidence["included_angles"] = json!(context.harmonic_angles);
    }
    Finding {
        id: format!(
            "openmm-ccma-hinge-{}-{}-{}-{}",
            motif.atom_ids[0], motif.atom_ids[1], motif.atom_ids[2], motif.atom_ids[3]
        ),
        severity: "warning".into(),
        kind: kind.into(),
        title: title.into(),
        explanation,
        atom_ids: motif.atom_ids.to_vec(),
        constraint_ids,
        evidence,
        limitations: vec![
            "This warning covers one isolated four-particle/five-constraint motif.".into(),
            "It models the supplied-state frozen-anchor first-update parameter Jacobian, not \
             the full floating-point trajectory."
                .into(),
            "Its spectral radius is a heuristic local expansion signal, not a convergence or \
             failure certificate; CPU, Common, and GPU kernels are not covered."
                .into(),
        ],
        remediation: Remediation {
            action: "Replay the minimal four-particle component; review starting coordinates and \
                     any missing closing-edge or HarmonicAngleForce coupling. No repair is applied."
                .into(),
            automatic: false,
        },
    }
}

fn positive_finite(value: &str) -> Option<f64> {
    value
        .parse::<f64>()
        .ok()
        .filter(|number| number.is_finite() && *number > 0.0)
}

fn nonnegative_finite(value: &str) -> Option<f64> {
    value
        .parse::<f64>()
        .ok()
        .filter(|number| number.is_finite() && *number >= 0.0)
}

fn pair(left: u64, right: u64) -> (u64, u64) {
    if left < right {
        (left, right)
    } else {
        (right, left)
    }
}
