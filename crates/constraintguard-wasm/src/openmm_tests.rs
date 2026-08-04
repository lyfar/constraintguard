use constraintguard_core::{AnalysisOptions, analyze_graph_with_openmm_context};

use super::{import_openmm_analysis_input, import_openmm_graph};

const XML: &str = include_str!("../../../fixtures/openmm/impossible-triangle.system.xml");
const PDB: &str = include_str!("../../../fixtures/openmm/impossible-triangle.pdb");
const ISSUE_XML: &str = include_str!("../../../fixtures/openmm/issue-3603.system.xml");
const ISSUE_PDB: &str = include_str!("../../../fixtures/openmm/issue-3603.pdb");

#[test]
fn imports_openmm_xml_and_optional_pdb() {
    let graph =
        import_openmm_graph(XML, Some(PDB), "system.xml", Some("model.pdb"), "8.5.2").unwrap();
    assert_eq!(graph.atoms.len(), 3);
    assert_eq!(graph.atoms[1].element, "H");
    assert_eq!(graph.atoms[1].position_nm, Some([1.0, 0.0, 0.0]));
    assert_eq!(
        graph
            .atoms
            .iter()
            .map(|atom| atom.label.as_deref())
            .collect::<Vec<_>>(),
        vec![Some("A:IMP1:H1"), Some("A:IMP1:H2"), Some("A:IMP1:H3")]
    );
    assert_eq!(graph.constraints[2].normalized_nm, "3");
    assert_eq!(graph.source.format, "openmm-system-xml+pdb");
    assert_eq!(
        graph.source.sha256,
        "7281eb2fdd735d03f5acf7fdf91f051ebf5828e9649f1c2a306ddd21ab23e12e"
    );

    let without_pdb = import_openmm_graph(XML, None, "system.xml", None, "unknown").unwrap();
    assert!(
        without_pdb
            .atoms
            .iter()
            .all(|atom| atom.position_nm.is_none())
    );
    assert_eq!(without_pdb.atoms[0].element, "unknown");
    assert_eq!(
        without_pdb.source.sha256,
        "b58849348b4257c96c703ba5c98ebae59eb35a795fa445a1b25bc2fce8057c09"
    );
}

#[test]
fn pdb_identity_uses_insertion_code_and_omits_blank_components() {
    let mut atom_lines = PDB
        .lines()
        .filter(|line| line.starts_with("ATOM"))
        .take(2)
        .map(|line| line.as_bytes().to_vec())
        .collect::<Vec<_>>();
    atom_lines[0][26] = b'B';
    atom_lines[1][12..16].fill(b' ');
    atom_lines[1][17..20].fill(b' ');
    atom_lines[1][21..27].fill(b' ');
    let pdb = String::from_utf8(atom_lines.join(&b'\n')).unwrap();
    let system = "<System><Particles><Particle mass=\"1\"/><Particle mass=\"1\"/>\
        </Particles><Constraints/></System>";

    let graph =
        import_openmm_graph(system, Some(&pdb), "system.xml", Some("model.pdb"), "8").unwrap();

    assert_eq!(graph.atoms[0].label.as_deref(), Some("A:IMP1B:H1"));
    assert_eq!(graph.atoms[1].label.as_deref(), Some("2"));
}

#[test]
fn browser_import_uses_the_serialized_openmm_version_when_available() {
    let graph = import_openmm_graph(
        ISSUE_XML,
        Some(ISSUE_PDB),
        "issue-3603.system.xml",
        Some("issue-3603.pdb"),
        "auto",
    )
    .unwrap();
    assert_eq!(graph.source.engine_version, "8.5.2");

    let graph_without_serialized_version =
        import_openmm_graph(XML, None, "system.xml", None, "auto").unwrap();
    assert_eq!(
        graph_without_serialized_version.source.engine_version,
        "unknown"
    );
}

#[test]
fn rejects_unsafe_or_out_of_range_openmm_inputs() {
    assert!(
        import_openmm_graph("<!DOCTYPE System><System/>", None, "bad.xml", None, "8")
            .unwrap_err()
            .contains("DTD")
    );
    let out_of_range = "<System><Particles><Particle mass=\"1\"/></Particles><Constraints>\
        <Constraint p1=\"0\" p2=\"1\" d=\"1\"/></Constraints></System>";
    assert!(
        import_openmm_graph(out_of_range, None, "bad.xml", None, "8")
            .unwrap_err()
            .contains("out of range")
    );
    assert!(
        import_openmm_graph("<System", None, "broken.xml", None, "8")
            .unwrap_err()
            .contains("invalid OpenMM System XML")
    );
}

#[test]
fn rejects_pdb_without_a_defensible_particle_mapping() {
    let mismatched_element = PDB.replacen("           H\n", "           C\n", 1);
    let error = import_openmm_graph(
        XML,
        Some(&mismatched_element),
        "system.xml",
        Some("mismatch.pdb"),
        "8",
    )
    .unwrap_err();
    assert!(error.contains("mass-element mapping"), "{error}");
}

#[test]
fn deliberately_rejects_hmr_and_virtual_site_pdb_pairing() {
    for mass in ["4", "0"] {
        let system = XML.replacen("mass=\"1\"", &format!("mass=\"{mass}\""), 1);
        let error = import_openmm_graph(&system, Some(PDB), "system.xml", Some("model.pdb"), "8")
            .unwrap_err();
        assert!(error.contains("XML-only exact analysis"), "{mass}: {error}");
    }
}

#[test]
fn rejects_standard_multiple_model_pdbs() {
    let multiple = format!("MODEL        1\n{PDB}ENDMDL\nMODEL        2\n{PDB}ENDMDL\n");
    let error = import_openmm_graph(
        XML,
        Some(&multiple),
        "system.xml",
        Some("multiple.pdb"),
        "8",
    )
    .unwrap_err();
    assert!(error.contains("multiple PDB models"), "{error}");
}

#[test]
fn rejects_decimal_expansion_and_aggregate_output_amplification() {
    let single = "<System><Particles><Particle mass=\"1\"/><Particle mass=\"1\"/></Particles>\
        <Constraints><Constraint d=\"1e10000\" p1=\"0\" p2=\"1\"/></Constraints></System>";
    let error = import_openmm_graph(single, None, "expanded.xml", None, "8").unwrap_err();
    assert!(error.contains("decimal expansion"), "{error}");

    let mut constraints = String::new();
    for _ in 0..600 {
        constraints.push_str("<Constraint d=\"1e1000\" p1=\"0\" p2=\"1\"/>");
    }
    let aggregate = format!(
        "<System><Particles><Particle mass=\"1\"/><Particle mass=\"1\"/></Particles>\
         <Constraints>{constraints}</Constraints></System>"
    );
    let error = import_openmm_graph(&aggregate, None, "aggregate.xml", None, "8").unwrap_err();
    assert!(error.contains("decimal output budget"), "{error}");
}

#[test]
fn issue_3603_xml_pdb_context_preserves_profile_and_drives_the_shared_core() {
    let input = import_openmm_analysis_input(
        ISSUE_XML,
        ISSUE_PDB,
        "issue-3603.system.xml",
        "issue-3603.pdb",
        "8.5.2",
        "Reference",
        "0.001",
        true,
    )
    .unwrap();
    assert_eq!(
        input.analysis_context.schema_version,
        "constraintguard-openmm-analysis-context-v0"
    );
    assert_eq!(input.analysis_context.particles[0].mass_dalton, "50");
    for (actual, expected) in input.analysis_context.positions[0]
        .position_nm
        .into_iter()
        .zip([5.566, 7.728, 3.213])
    {
        assert!((actual - expected).abs() < 1e-12);
    }
    assert!(input.analysis_context.harmonic_angles.is_empty());
    assert_eq!(input.analysis_context.profile.platform, "Reference");
    assert_eq!(
        input.analysis_context.profile.serialized_openmm_version,
        "8.5.2"
    );

    let diagnostic = analyze_graph_with_openmm_context(
        &input.graph,
        &input.analysis_context,
        &AnalysisOptions::default(),
    )
    .unwrap();
    assert_eq!(diagnostic.summary.status, "warn");
    assert_eq!(
        diagnostic
            .summary
            .coverage
            .openmm_bounded_hinge_components_recognized,
        1
    );
    assert_eq!(
        diagnostic
            .summary
            .coverage
            .openmm_hinge_numerical_screens_evaluated,
        1
    );
    assert_eq!(diagnostic.findings[0].evidence["result"], "risk-signal");
}

#[test]
fn numerical_import_requires_explicit_particle_order_declaration() {
    let error = import_openmm_analysis_input(
        ISSUE_XML,
        ISSUE_PDB,
        "issue.xml",
        "issue.pdb",
        "8.5.2",
        "Reference",
        "0.001",
        false,
    )
    .unwrap_err();
    assert!(error.contains("explicit declaration"), "{error}");
}

#[test]
fn numerical_import_rejects_non_reference_platforms() {
    let error = import_openmm_analysis_input(
        ISSUE_XML,
        ISSUE_PDB,
        "issue.xml",
        "issue.pdb",
        "8.5.2",
        "CPU",
        "0.001",
        true,
    )
    .unwrap_err();
    assert!(error.contains("only the Reference platform"), "{error}");
}

#[test]
fn numerical_import_rejects_invalid_tolerances_and_unattested_versions() {
    for tolerance in ["0", "1", "2", "1e-400", "1e1025"] {
        let error = import_openmm_analysis_input(
            ISSUE_XML,
            ISSUE_PDB,
            "issue.xml",
            "issue.pdb",
            "8.5.2",
            "Reference",
            tolerance,
            true,
        )
        .unwrap_err();
        assert!(error.contains("tolerance"), "{tolerance}: {error}");
    }

    for xml in [
        ISSUE_XML.replace("openmmVersion=\"8.5.2\"", "openmmVersion=\"8.5.1\""),
        ISSUE_XML.replace(" openmmVersion=\"8.5.2\"", ""),
    ] {
        let error = import_openmm_analysis_input(
            &xml,
            ISSUE_PDB,
            "issue.xml",
            "issue.pdb",
            "8.5.2",
            "Reference",
            "0.001",
            true,
        )
        .unwrap_err();
        assert!(
            error.contains("serialized OpenMM version")
                || error.contains("XmlSerializer openmmVersion"),
            "{error}"
        );
    }

    let error = import_openmm_analysis_input(
        ISSUE_XML,
        ISSUE_PDB,
        "issue.xml",
        "issue.pdb",
        "8.5.1",
        "Reference",
        "0.001",
        true,
    )
    .unwrap_err();
    assert!(error.contains("requires declared version 8.5.2"), "{error}");
}
