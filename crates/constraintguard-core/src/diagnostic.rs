use std::{
    collections::{BTreeMap, BTreeSet},
    str::FromStr,
};

use num_rational::BigRational;
use num_traits::ToPrimitive;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use thiserror::Error;

use crate::{
    Atom, Constraint, ConstraintGraph, DecimalError, ExactDecimal, Source, TriangleCertificate,
    TriangleClass, classify_triangle,
    openmm::{OpenMmAnalysisContext, ccma_analysis},
};

#[derive(Clone, Debug)]
pub struct AnalysisOptions {
    pub run_id: String,
    pub created_at: String,
    pub scan_ms: f64,
    pub tool_version: String,
}

impl Default for AnalysisOptions {
    fn default() -> Self {
        Self {
            run_id: "constraintguard-core".into(),
            created_at: "1970-01-01T00:00:00Z".into(),
            scan_ms: 0.0,
            tool_version: env!("CARGO_PKG_VERSION").into(),
        }
    }
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct DiagnosticResult {
    pub schema_version: String,
    pub run_id: String,
    pub created_at: String,
    pub source: Source,
    pub summary: Summary,
    pub model: Model,
    pub findings: Vec<Finding>,
    pub provenance: Provenance,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct Summary {
    pub status: String,
    pub finding_count: usize,
    pub scan_ms: f64,
    pub coverage: Coverage,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct Coverage {
    pub exact_complete_triangles_examined: usize,
    pub openmm_bounded_hinge_components_recognized: usize,
    pub openmm_hinge_numerical_screens_evaluated: usize,
    pub openmm_hinge_static_warnings: usize,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct Model {
    pub atoms: Vec<ModelAtom>,
    pub constraints: Vec<ModelConstraint>,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct ModelAtom {
    pub id: u64,
    pub element: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub label: Option<String>,
    pub position: [f64; 3],
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct ModelConstraint {
    pub id: String,
    pub atom_ids: [u64; 2],
    pub target_distance: f64,
    pub unit: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct Finding {
    pub id: String,
    pub severity: String,
    pub kind: String,
    pub title: String,
    pub explanation: String,
    pub atom_ids: Vec<u64>,
    pub constraint_ids: Vec<String>,
    pub evidence: Value,
    pub limitations: Vec<String>,
    pub remediation: Remediation,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct Remediation {
    pub action: String,
    pub automatic: bool,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct Provenance {
    pub tool_version: String,
    pub math_sources: Vec<String>,
    pub limitations: Vec<String>,
}

#[derive(Debug, Error)]
pub enum DiagnosticError {
    #[error("invalid graph JSON: {0}")]
    Json(#[from] serde_json::Error),
    #[error("unsupported graph schema version: {0}")]
    SchemaVersion(String),
    #[error("duplicate atom id: {0}")]
    DuplicateAtom(u64),
    #[error("constraint {constraint_id} refers to unknown atom {atom_id}")]
    UnknownAtom { constraint_id: String, atom_id: u64 },
    #[error("constraint {0} joins an atom to itself")]
    SelfConstraint(String),
    #[error("duplicate constrained pair: {0}-{1}")]
    DuplicatePair(u64, u64),
    #[error("constraint {constraint_id} has invalid normalized distance: {source}")]
    Decimal {
        constraint_id: String,
        #[source]
        source: DecimalError,
    },
    #[error("constraint {0} has a non-positive normalized distance")]
    NonPositiveDistance(String),
    #[error("constraint {0} cannot be represented in the diagnostic number field")]
    UnrepresentableDistance(String),
    #[error("invalid OpenMM analysis context: {0}")]
    OpenMmContext(String),
}

pub fn analyze_json(input: &str, options: &AnalysisOptions) -> Result<String, DiagnosticError> {
    let graph: ConstraintGraph = serde_json::from_str(input)?;
    Ok(serde_json::to_string(&analyze_graph(&graph, options)?)?)
}

pub fn analyze_openmm_json(
    graph_input: &str,
    context_input: &str,
    options: &AnalysisOptions,
) -> Result<String, DiagnosticError> {
    let graph: ConstraintGraph = serde_json::from_str(graph_input)?;
    let context: OpenMmAnalysisContext = serde_json::from_str(context_input)
        .map_err(|error| DiagnosticError::OpenMmContext(error.to_string()))?;
    Ok(serde_json::to_string(&analyze_graph_with_openmm_context(
        &graph, &context, options,
    )?)?)
}

pub fn analyze_graph(
    graph: &ConstraintGraph,
    options: &AnalysisOptions,
) -> Result<DiagnosticResult, DiagnosticError> {
    analyze_graph_internal(graph, None, options)
}

pub fn analyze_graph_with_openmm_context(
    graph: &ConstraintGraph,
    context: &OpenMmAnalysisContext,
    options: &AnalysisOptions,
) -> Result<DiagnosticResult, DiagnosticError> {
    analyze_graph_internal(graph, Some(context), options)
}

fn analyze_graph_internal(
    graph: &ConstraintGraph,
    openmm_context: Option<&OpenMmAnalysisContext>,
    options: &AnalysisOptions,
) -> Result<DiagnosticResult, DiagnosticError> {
    validate_metadata(graph)?;
    let atom_ids: BTreeSet<_> = graph.atoms.iter().map(|atom| atom.id).collect();
    if atom_ids.len() != graph.atoms.len() {
        let duplicate = graph
            .atoms
            .iter()
            .find(|atom| graph.atoms.iter().filter(|item| item.id == atom.id).count() > 1)
            .expect("duplicate exists");
        return Err(DiagnosticError::DuplicateAtom(duplicate.id));
    }

    let mut edges = BTreeMap::new();
    let mut adjacency: BTreeMap<u64, BTreeSet<u64>> = BTreeMap::new();
    let mut model_constraints = Vec::with_capacity(graph.constraints.len());
    for constraint in &graph.constraints {
        let pair = normalized_pair(constraint, &atom_ids)?;
        let distance = ExactDecimal::from_str(&constraint.normalized_nm).map_err(|source| {
            DiagnosticError::Decimal {
                constraint_id: constraint.id.clone(),
                source,
            }
        })?;
        if !distance.is_positive() {
            return Err(DiagnosticError::NonPositiveDistance(constraint.id.clone()));
        }
        let target_distance = distance
            .to_f64()
            .ok_or_else(|| DiagnosticError::UnrepresentableDistance(constraint.id.clone()))?;
        if edges.insert(pair, (constraint, distance)).is_some() {
            return Err(DiagnosticError::DuplicatePair(pair.0, pair.1));
        }
        adjacency.entry(pair.0).or_default().insert(pair.1);
        adjacency.entry(pair.1).or_default().insert(pair.0);
        model_constraints.push(ModelConstraint {
            id: constraint.id.clone(),
            atom_ids: constraint.atom_ids,
            target_distance,
            unit: "nm".into(),
        });
    }

    let mut findings = Vec::new();
    let mut exact_complete_triangles_examined = 0;
    for &(a, b) in edges.keys() {
        let neighbors_a = &adjacency[&a];
        let neighbors_b = &adjacency[&b];
        for &c in neighbors_a.intersection(neighbors_b) {
            if c <= b {
                continue;
            }
            let pairs = [(a, b), (a, c), (b, c)];
            let edge_values = pairs
                .iter()
                .map(|pair| edges.get(pair).expect("triangle edge exists"))
                .collect::<Vec<_>>();
            exact_complete_triangles_examined += 1;
            let certificate =
                classify_triangle(&edge_values[0].1, &edge_values[1].1, &edge_values[2].1);
            if certificate.class != TriangleClass::Feasible {
                findings.push(make_finding(pairs, &edge_values, &certificate));
            }
        }
    }
    let ccma = ccma_analysis(graph, openmm_context).map_err(DiagnosticError::OpenMmContext)?;
    findings.extend(ccma.findings);

    let status = if findings.iter().any(|finding| finding.severity == "error") {
        "fail"
    } else if findings.is_empty() {
        "pass"
    } else {
        "warn"
    };
    let uses_display_layout = graph.atoms.iter().any(|atom| atom.position_nm.is_none());
    let mut provenance_limitations = vec![
        "Exact findings cover complete three-vertex constraint subgraphs only.".into(),
        "The diagnostic does not solve arbitrary sparse or noisy distance completion.".into(),
        "The diagnostic does not certify a floating-point constraint solver.".into(),
    ];
    if uses_display_layout {
        provenance_limitations.push(
            "Atoms without imported coordinates use a deterministic display-only line layout."
                .into(),
        );
    }
    if graph.source.format == "openmm-system-xml+pdb" {
        provenance_limitations.push(
            "PDB coordinates are paired by particle order after sequential-serial and \
             mass-element compatibility checks. System XML has no atom identities, so this \
             does not prove common topology or file provenance."
                .into(),
        );
    }
    Ok(DiagnosticResult {
        schema_version: "constraintguard-diagnostic-v0".into(),
        run_id: options.run_id.clone(),
        created_at: options.created_at.clone(),
        source: graph.source.clone(),
        summary: Summary {
            status: status.into(),
            finding_count: findings.len(),
            scan_ms: options.scan_ms,
            coverage: Coverage {
                exact_complete_triangles_examined,
                openmm_bounded_hinge_components_recognized: ccma
                    .coverage
                    .bounded_hinge_components_recognized,
                openmm_hinge_numerical_screens_evaluated: ccma.coverage.numerical_screens_evaluated,
                openmm_hinge_static_warnings: ccma.coverage.static_warnings,
            },
        },
        model: Model {
            atoms: graph
                .atoms
                .iter()
                .enumerate()
                .map(|(index, atom)| model_atom(atom, index))
                .collect(),
            constraints: model_constraints,
        },
        findings,
        provenance: Provenance {
            tool_version: options.tool_version.clone(),
            math_sources: vec![
                "Lean Pool #271 DistanceGeometry.schoenberg".into(),
                "Lean Pool #271 cayleyMenger_det_triangle".into(),
                "Lean Pool #271 cayleyMenger_det_triangle_centeredGram".into(),
            ],
            limitations: provenance_limitations,
        },
    })
}

fn validate_metadata(graph: &ConstraintGraph) -> Result<(), DiagnosticError> {
    if graph.schema_version != "constraintguard-graph-v0" {
        return Err(DiagnosticError::SchemaVersion(graph.schema_version.clone()));
    }
    Ok(())
}

fn normalized_pair(
    constraint: &Constraint,
    atom_ids: &BTreeSet<u64>,
) -> Result<(u64, u64), DiagnosticError> {
    let [a, b] = constraint.atom_ids;
    for atom_id in [a, b] {
        if !atom_ids.contains(&atom_id) {
            return Err(DiagnosticError::UnknownAtom {
                constraint_id: constraint.id.clone(),
                atom_id,
            });
        }
    }
    if a == b {
        return Err(DiagnosticError::SelfConstraint(constraint.id.clone()));
    }
    Ok(if a < b { (a, b) } else { (b, a) })
}

fn model_atom(atom: &Atom, display_index: usize) -> ModelAtom {
    ModelAtom {
        id: atom.id,
        element: atom.element.clone(),
        label: atom.label.clone(),
        position: atom.position_nm.unwrap_or([display_index as f64, 0.0, 0.0]),
    }
}

fn rational_json(value: &BigRational) -> Value {
    json!({
        "numerator": value.numer().to_string(),
        "denominator": value.denom().to_string(),
        "approximate": value.to_f64(),
    })
}

fn make_finding(
    pairs: [(u64, u64); 3],
    edges: &[&(&Constraint, ExactDecimal)],
    certificate: &TriangleCertificate,
) -> Finding {
    let atom_ids = vec![pairs[0].0, pairs[0].1, pairs[1].1];
    let constraint_ids = edges.iter().map(|edge| edge.0.id.clone()).collect();
    let (severity, kind, title, explanation, result, action) = match certificate.class {
        TriangleClass::Impossible => (
            "error",
            "exact_infeasibility",
            "Impossible constrained triangle",
            "The three exact target distances cannot occur in Euclidean space.",
            "false",
            "Correct at least one target distance before creating the simulation context.",
        ),
        TriangleClass::Degenerate => (
            "warning",
            "degeneracy",
            "Degenerate constrained triangle",
            "The three exact target distances force collinear atom positions.",
            "boundary",
            "Review whether an exactly collinear constrained triangle is intended.",
        ),
        TriangleClass::Feasible => unreachable!("feasible triangles do not produce findings"),
    };
    Finding {
        id: format!("triangle-{}-{}-{}", atom_ids[0], atom_ids[1], atom_ids[2]),
        severity: severity.into(),
        kind: kind.into(),
        title: title.into(),
        explanation: explanation.into(),
        atom_ids,
        constraint_ids,
        evidence: json!({
            "predicate": "anchored Gram matrix is positive semidefinite",
            "result": result,
            "classification": certificate.class,
            "gram_determinant_exact": rational_json(&certificate.gram_determinant),
            "triangle_margin_exact": rational_json(&certificate.triangle_margin),
        }),
        limitations: vec![
            "This exact check covers a complete three-vertex constraint subgraph.".into(),
            "It does not solve arbitrary sparse or noisy distance completion.".into(),
        ],
        remediation: Remediation {
            action: action.into(),
            automatic: false,
        },
    }
}

#[cfg(test)]
mod tests {
    use super::{AnalysisOptions, DiagnosticError, analyze_json};
    use serde_json::json;

    const GRAPH: &str = include_str!("../../../fixtures/demo/impossible-triangle.graph.json");

    #[test]
    fn impossible_fixture_emits_exact_failure() {
        let output = analyze_json(GRAPH, &AnalysisOptions::default()).unwrap();
        let value: serde_json::Value = serde_json::from_str(&output).unwrap();
        assert_eq!(value["summary"]["status"], "fail");
        assert_eq!(
            value["summary"]["coverage"]["exact_complete_triangles_examined"],
            1
        );
        assert_eq!(value["findings"][0]["kind"], "exact_infeasibility");
        assert_eq!(
            value["findings"][0]["evidence"]["gram_determinant_exact"]["numerator"],
            "-45"
        );
        assert_eq!(
            value["findings"][0]["evidence"]["gram_determinant_exact"]["denominator"],
            "4"
        );
    }

    #[test]
    fn invalid_non_finite_distance_is_rejected() {
        let input = GRAPH.replace("\"3.0\"", "\"NaN\"");
        assert!(matches!(
            analyze_json(&input, &AnalysisOptions::default()),
            Err(DiagnosticError::Decimal { .. })
        ));
    }

    #[test]
    fn missing_coordinates_get_an_explicit_display_only_layout() {
        let input = GRAPH.replace(", \"position_nm\": [0.0, 0.0, 0.0]", "");
        let output = analyze_json(&input, &AnalysisOptions::default()).unwrap();
        let value: serde_json::Value = serde_json::from_str(&output).unwrap();
        assert_eq!(
            value["model"]["atoms"][1]["position"],
            json!([1.0, 0.0, 0.0])
        );
        assert!(
            value["provenance"]["limitations"]
                .as_array()
                .unwrap()
                .iter()
                .any(|item| item.as_str().unwrap().contains("display-only"))
        );
    }

    #[test]
    fn pdb_mapping_limitation_survives_into_the_report() {
        let mut input: serde_json::Value = serde_json::from_str(GRAPH).unwrap();
        input["source"]["format"] = json!("openmm-system-xml+pdb");
        let output = analyze_json(&input.to_string(), &AnalysisOptions::default()).unwrap();
        let value: serde_json::Value = serde_json::from_str(&output).unwrap();
        assert!(
            value["provenance"]["limitations"]
                .as_array()
                .unwrap()
                .iter()
                .any(|item| item
                    .as_str()
                    .unwrap()
                    .contains("does not prove common topology"))
        );
    }

    #[test]
    fn sparse_large_graph_enumerates_only_complete_constraint_triangles() {
        let atoms = (0..10_000)
            .map(|id| json!({"id": id, "element": "H", "position_nm": [0.0, 0.0, 0.0]}))
            .collect::<Vec<_>>();
        let graph = json!({
            "schema_version": "constraintguard-graph-v0",
            "source": {
                "name": "sparse-regression",
                "format": "test",
                "engine": "test",
                "engine_version": "0",
                "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
            },
            "atoms": atoms,
            "constraints": [
                {"id": "later-1", "atom_ids": [80, 90], "original_value": "1", "original_unit": "nm", "normalized_nm": "1"},
                {"id": "later-2", "atom_ids": [80, 100], "original_value": "1", "original_unit": "nm", "normalized_nm": "1"},
                {"id": "later-3", "atom_ids": [90, 100], "original_value": "3", "original_unit": "nm", "normalized_nm": "3"},
                {"id": "first-1", "atom_ids": [1, 2], "original_value": "1", "original_unit": "nm", "normalized_nm": "1"},
                {"id": "first-2", "atom_ids": [1, 3], "original_value": "1", "original_unit": "nm", "normalized_nm": "1"},
                {"id": "first-3", "atom_ids": [2, 3], "original_value": "2", "original_unit": "nm", "normalized_nm": "2"}
            ]
        });

        let output = analyze_json(&graph.to_string(), &AnalysisOptions::default()).unwrap();
        let value: serde_json::Value = serde_json::from_str(&output).unwrap();
        assert_eq!(value["summary"]["finding_count"], 2);
        assert_eq!(
            value["summary"]["coverage"]["exact_complete_triangles_examined"],
            2
        );
        assert_eq!(value["findings"][0]["id"], "triangle-1-2-3");
        assert_eq!(value["findings"][1]["id"], "triangle-80-90-100");
    }
}
