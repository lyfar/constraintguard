//! Thin Web Worker-compatible binding over `constraintguard-core`.
//!
//! This crate contains no geometry logic. A worker imports the generated WASM
//! module and calls [`analyze`]; native callers use the same core entry point.

use constraintguard_core::{AnalysisOptions, analyze_json, analyze_openmm_json};
use wasm_bindgen::prelude::*;

mod import;
mod lammps;
mod openmm;

/// Analyze a normalized graph with deterministic metadata for the local demo.
#[wasm_bindgen]
pub fn check_graph(graph_json: &str) -> Result<String, JsError> {
    analyze(graph_json, "constraintguard-wasm", "1970-01-01T00:00:00Z")
}

#[wasm_bindgen]
pub fn analyze(graph_json: &str, run_id: &str, created_at: &str) -> Result<String, JsError> {
    let options = AnalysisOptions {
        run_id: run_id.into(),
        created_at: created_at.into(),
        ..AnalysisOptions::default()
    };
    analyze_json(graph_json, &options).map_err(|error| JsError::new(&error.to_string()))
}

/// Analyze a graph with a separate versioned OpenMM numerical context.
#[wasm_bindgen]
pub fn analyze_openmm(
    graph_json: &str,
    context_json: &str,
    run_id: &str,
    created_at: &str,
) -> Result<String, JsError> {
    let options = AnalysisOptions {
        run_id: run_id.into(),
        created_at: created_at.into(),
        ..AnalysisOptions::default()
    };
    analyze_openmm_json(graph_json, context_json, &options)
        .map_err(|error| JsError::new(&error.to_string()))
}

/// Parse a bounded OpenMM System XML and optional single-model PDB locally.
#[wasm_bindgen]
pub fn import_openmm(
    system_xml: &str,
    pdb: Option<String>,
    system_name: &str,
    pdb_name: Option<String>,
    engine_version: &str,
) -> Result<String, JsError> {
    let graph = openmm::import_openmm_graph(
        system_xml,
        pdb.as_deref(),
        system_name,
        pdb_name.as_deref(),
        engine_version,
    )
    .map_err(|error| JsError::new(&error))?;
    serde_json::to_string(&graph).map_err(|error| JsError::new(&error.to_string()))
}

/// Parse a bounded OpenMM XML/PDB pair and preserve its numerical context.
#[wasm_bindgen]
#[allow(clippy::too_many_arguments)]
pub fn import_openmm_analysis(
    system_xml: &str,
    pdb: &str,
    system_name: &str,
    pdb_name: &str,
    openmm_version: &str,
    platform: &str,
    tolerance: &str,
    particle_order_confirmed: bool,
) -> Result<String, JsError> {
    let input = openmm::import_openmm_analysis_input(
        system_xml,
        pdb,
        system_name,
        pdb_name,
        openmm_version,
        platform,
        tolerance,
        particle_order_confirmed,
    )
    .map_err(|error| JsError::new(&error))?;
    serde_json::to_string(&input).map_err(|error| JsError::new(&error.to_string()))
}

/// Parse ConstraintGuard's bounded LAMMPS JSON fixture locally.
#[wasm_bindgen]
pub fn import_lammps_fixture(payload: &str, name: &str) -> Result<String, JsError> {
    let graph = lammps::import_lammps_graph(payload, name).map_err(|error| JsError::new(&error))?;
    serde_json::to_string(&graph).map_err(|error| JsError::new(&error.to_string()))
}

#[cfg(test)]
mod tests {
    use constraintguard_core::{AnalysisOptions, analyze_json};

    use super::{analyze, check_graph};

    const GRAPH: &str = include_str!("../../../fixtures/demo/impossible-triangle.graph.json");

    #[test]
    fn native_binding_and_core_are_byte_equivalent() {
        let expected = analyze_json(
            GRAPH,
            &AnalysisOptions {
                run_id: "parity".into(),
                created_at: "2026-07-28T00:00:00Z".into(),
                ..AnalysisOptions::default()
            },
        )
        .unwrap();
        let actual = analyze(GRAPH, "parity", "2026-07-28T00:00:00Z").unwrap();
        assert_eq!(actual.as_bytes(), expected.as_bytes());
    }

    #[test]
    fn demo_export_uses_deterministic_metadata() {
        let output = check_graph(GRAPH).unwrap();
        let value: serde_json::Value = serde_json::from_str(&output).unwrap();
        assert_eq!(value["run_id"], "constraintguard-wasm");
        assert_eq!(value["created_at"], "1970-01-01T00:00:00Z");
    }
}
