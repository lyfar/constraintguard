use constraintguard_core::{
    AnalysisOptions, Atom, Constraint, ConstraintGraph, OpenMmAnalysisContext, OpenMmHarmonicAngle,
    OpenMmInputHashes, OpenMmParticle, OpenMmPosition, OpenMmProfile, Source, analyze_graph,
    analyze_graph_with_openmm_context,
};

const POSITIONS: [[f64; 3]; 4] = [
    [5.566, 7.728, 3.213],
    [5.494, 7.973, 3.631],
    [5.354, 7.788, 3.773],
    [5.295, 7.811, 4.307],
];
const EDGES: [(u64, u64, &str); 5] = [
    (0, 1, "0.4904"),
    (0, 2, "0.6019"),
    (1, 2, "0.2719"),
    (3, 1, "0.7237"),
    (3, 2, "0.5376"),
];

fn issue_graph() -> ConstraintGraph {
    ConstraintGraph {
        schema_version: "constraintguard-graph-v0".into(),
        source: Source {
            name: "issue-3603.system.xml+issue-3603.pdb".into(),
            format: "openmm-system-xml+pdb".into(),
            sha256: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa".into(),
            engine: "OpenMM".into(),
            engine_version: "8.5.2".into(),
        },
        atoms: POSITIONS
            .into_iter()
            .enumerate()
            .map(|(id, position_nm)| Atom {
                id: id as u64,
                element: "unknown".into(),
                label: None,
                position_nm: Some(position_nm),
            })
            .collect(),
        constraints: EDGES
            .into_iter()
            .enumerate()
            .map(|(id, (left, right, distance))| Constraint {
                id: format!("openmm-constraint-{id}"),
                atom_ids: [left, right],
                original_value: distance.into(),
                original_unit: "nm".into(),
                normalized_nm: distance.into(),
            })
            .collect(),
    }
}

fn issue_context(tolerance: &str) -> OpenMmAnalysisContext {
    OpenMmAnalysisContext {
        schema_version: "constraintguard-openmm-analysis-context-v0".into(),
        input_hashes: OpenMmInputHashes {
            system_sha256: "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
                .into(),
            pdb_sha256: "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc".into(),
            combined_sha256: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                .into(),
        },
        profile: OpenMmProfile {
            openmm_version: "8.5.2".into(),
            serialized_openmm_version: "8.5.2".into(),
            platform: "Reference".into(),
            tolerance: tolerance.into(),
            inverse_matrix_element_cutoff: "0.02".into(),
        },
        coordinate_mapping: "declared-particle-order".into(),
        particles: (0..4)
            .map(|atom_id| OpenMmParticle {
                atom_id,
                mass_dalton: "50".into(),
            })
            .collect(),
        positions: POSITIONS
            .into_iter()
            .enumerate()
            .map(|(atom_id, position_nm)| OpenMmPosition {
                atom_id: atom_id as u64,
                position_nm,
            })
            .collect(),
        harmonic_angles: Vec::new(),
        virtual_site_count: 0,
        uses_periodic_boundary_conditions: false,
    }
}

fn result_with_context(
    graph: &ConstraintGraph,
    context: &OpenMmAnalysisContext,
) -> serde_json::Value {
    serde_json::to_value(
        analyze_graph_with_openmm_context(graph, context, &AnalysisOptions::default()).unwrap(),
    )
    .unwrap()
}

#[test]
fn issue_3603_profile_emits_bounded_numerical_warning() {
    let result = result_with_context(&issue_graph(), &issue_context("0.001"));
    assert_eq!(result["summary"]["status"], "warn");
    assert_eq!(
        result["summary"]["coverage"]["openmm_bounded_hinge_components_recognized"],
        1
    );
    assert_eq!(
        result["summary"]["coverage"]["openmm_hinge_numerical_screens_evaluated"],
        1
    );
    assert_eq!(
        result["summary"]["coverage"]["openmm_hinge_static_warnings"],
        0
    );
    let finding = &result["findings"][0];
    assert_eq!(finding["kind"], "numerical_instability");
    assert_eq!(finding["evidence"]["result"], "risk-signal");
    let rho = finding["evidence"]["spectral_radius"].as_f64().unwrap();
    let eigenvalue = finding["evidence"]["dominant_jacobian_eigenvalue"][0]
        .as_f64()
        .unwrap();
    let schur_error = finding["evidence"]["schur_backward_error"]
        .as_f64()
        .unwrap();
    let finite_difference_error = finding["evidence"]["finite_difference_max_abs_error"]
        .as_f64()
        .unwrap();
    assert!((rho - 1.757_229_786_469_273_4).abs() < 1e-10, "{rho}");
    assert!((eigenvalue + 1.757_229_786_469_273_4).abs() < 1e-10);
    assert!(schur_error < 1e-10, "{schur_error}");
    assert!(finite_difference_error < 1e-6, "{finite_difference_error}");
    assert!(
        finding["explanation"]
            .as_str()
            .unwrap()
            .contains("not a convergence or failure certificate")
    );
    assert_eq!(finding["evidence"]["local_non_contraction_reference"], 1.0);
    assert!(
        finding["evidence"]
            .get("theoretical_instability_boundary")
            .is_none()
    );
}

#[test]
fn issue_3603_at_loose_tolerance_skips_numerical_signal() {
    let result = result_with_context(&issue_graph(), &issue_context("0.01"));
    assert_eq!(result["summary"]["status"], "pass");
    assert!(result["findings"].as_array().unwrap().is_empty());
    assert_eq!(
        result["summary"]["coverage"]["openmm_bounded_hinge_components_recognized"],
        1
    );
    assert_eq!(
        result["summary"]["coverage"]["openmm_hinge_numerical_screens_evaluated"],
        1
    );
    assert_eq!(
        result["summary"]["coverage"]["openmm_hinge_static_warnings"],
        0
    );
}

#[test]
fn xml_only_openmm_keeps_static_warning_but_generic_graph_does_not() {
    let graph = issue_graph();
    let result = analyze_graph(&graph, &AnalysisOptions::default()).unwrap();
    assert_eq!(result.summary.status, "warn");
    assert_eq!(
        result
            .summary
            .coverage
            .openmm_bounded_hinge_components_recognized,
        1
    );
    assert_eq!(result.summary.coverage.openmm_hinge_static_warnings, 1);
    assert_eq!(
        result
            .summary
            .coverage
            .openmm_hinge_numerical_screens_evaluated,
        0
    );
    assert_eq!(
        result.findings[0].evidence["result"],
        "numerical-screen-not-evaluated"
    );
    assert_eq!(result.findings[0].kind, "openmm_hinge_review");

    let mut generic = graph;
    generic.source.engine = "LAMMPS".into();
    let generic_result = analyze_graph(&generic, &AnalysisOptions::default()).unwrap();
    assert_eq!(generic_result.summary.status, "pass");
    assert!(generic_result.findings.is_empty());
    assert_eq!(
        generic_result
            .summary
            .coverage
            .openmm_bounded_hinge_components_recognized,
        0
    );
}

#[test]
fn closing_edge_angles_and_embedded_components_have_explicit_bounded_outcomes() {
    let mut closed = issue_graph();
    closed.constraints.push(Constraint {
        id: "closing-edge".into(),
        atom_ids: [0, 3],
        original_value: "0.5".into(),
        original_unit: "nm".into(),
        normalized_nm: "0.5".into(),
    });
    assert!(
        analyze_graph(&closed, &AnalysisOptions::default())
            .unwrap()
            .findings
            .is_empty()
    );

    let graph = issue_graph();
    let mut with_angles = issue_context("0.001");
    let first_filling_angle = OpenMmHarmonicAngle {
        atom_ids: [0, 1, 3],
        angle_radians: "2.1".into(),
        force_constant: "0".into(),
    };
    with_angles.harmonic_angles = vec![first_filling_angle.clone()];
    assert_eq!(
        result_with_context(&graph, &with_angles)["findings"][0]["evidence"]["result"],
        "numerical-screen-not-evaluated",
        "one filling angle keeps the motif but prevents an unsupported numerical claim"
    );
    assert!(
        result_with_context(&graph, &with_angles)["findings"][0]["evidence"]["reason"]
            .as_str()
            .unwrap()
            .contains("partial CCMA coupling")
    );
    with_angles.harmonic_angles = vec![
        first_filling_angle,
        OpenMmHarmonicAngle {
            atom_ids: [0, 2, 3],
            angle_radians: "2.2".into(),
            force_constant: "0".into(),
        },
    ];
    let two_angle_finding = &result_with_context(&graph, &with_angles)["findings"][0];
    assert_eq!(
        two_angle_finding["evidence"]["result"],
        "numerical-screen-not-evaluated"
    );
    assert!(
        two_angle_finding["evidence"]["reason"]
            .as_str()
            .unwrap()
            .contains("Two missing-edge HarmonicAngleForce couplings")
    );

    let mut embedded = graph;
    embedded.atoms.push(Atom {
        id: 4,
        element: "unknown".into(),
        label: None,
        position_nm: Some([0.0, 0.0, 0.0]),
    });
    embedded.constraints.push(Constraint {
        id: "embedded".into(),
        atom_ids: [3, 4],
        original_value: "1".into(),
        original_unit: "nm".into(),
        normalized_nm: "1".into(),
    });
    assert!(
        analyze_graph(&embedded, &AnalysisOptions::default())
            .unwrap()
            .findings
            .is_empty()
    );

    let mut duplicate = issue_graph();
    duplicate.constraints.push(duplicate.constraints[0].clone());
    duplicate.constraints.last_mut().unwrap().id = "duplicate-pair".into();
    assert!(
        analyze_graph(&duplicate, &AnalysisOptions::default())
            .unwrap_err()
            .to_string()
            .contains("duplicate constrained pair"),
        "duplicate constrained pairs are rejected before motif classification"
    );
}

#[test]
fn distance_scaled_inverse_cutoff_is_applied_to_the_actual_reference_map() {
    let graph = issue_graph();
    let mut context = issue_context("0.001");
    for (particle, mass) in context
        .particles
        .iter_mut()
        .zip(["4", "1200", "60", "6000"])
    {
        particle.mass_dalton = mass.into();
    }
    let finding = &result_with_context(&graph, &context)["findings"][0];
    assert!(
        finding["evidence"]["cutoff_zeroed_entry_count"]
            .as_u64()
            .unwrap()
            >= 1
    );
    let preconditioner = finding["evidence"]["thresholded_reference_preconditioner"]
        .as_array()
        .unwrap();
    assert!(
        preconditioner
            .iter()
            .flat_map(|row| row.as_array().unwrap())
            .any(|entry| entry.as_f64() == Some(0.0))
    );
}

#[test]
fn spectral_radius_buffer_marks_near_boundary_case_inconclusive() {
    let positions = [
        [
            -0.087_850_541_500_551_66,
            0.482_382_923_562_565_96,
            0.000_081_57,
        ],
        [-0.000_108_76, 0.000_135_95, -0.000_027_19],
        [0.271_927_19, -0.000_163_14, 0.000_108_76],
        [
            0.567_512_288_036_042_8,
            -0.172_307_272_859_774_7,
            0.414_436_556_255_790_07,
        ],
    ];
    let mut graph = issue_graph();
    for (atom, position) in graph.atoms.iter_mut().zip(positions) {
        atom.position_nm = Some(position);
    }
    let mut context = issue_context("0.0001");
    for (position, coordinates) in context.positions.iter_mut().zip(positions) {
        position.position_nm = coordinates;
    }

    let finding = &result_with_context(&graph, &context)["findings"][0];
    assert_eq!(finding["evidence"]["result"], "inconclusive-boundary");
    assert_eq!(finding["kind"], "openmm_hinge_review");
    let rho = finding["evidence"]["spectral_radius"].as_f64().unwrap();
    assert!((0.95..=1.05).contains(&rho), "{rho}");
}

#[test]
fn unsupported_profiles_and_missing_numerical_inputs_fail_closed_to_static_warning() {
    let graph = issue_graph();
    let mut cases = Vec::new();

    let mut common = issue_context("0.001");
    common.profile.platform = "Common".into();
    cases.push(common);

    let mut cpu = issue_context("0.001");
    cpu.profile.platform = "CPU".into();
    cases.push(cpu);

    let mut virtual_sites = issue_context("0.001");
    virtual_sites.virtual_site_count = 1;
    cases.push(virtual_sites);

    let mut periodic = issue_context("0.001");
    periodic.uses_periodic_boundary_conditions = true;
    cases.push(periodic);

    let mut zero_mass = issue_context("0.001");
    zero_mass.particles[0].mass_dalton = "0".into();
    cases.push(zero_mass);

    let mut no_pdb = issue_context("0.001");
    no_pdb.positions.clear();
    cases.push(no_pdb);

    for context in cases {
        let result = result_with_context(&graph, &context);
        let finding = &result["findings"][0];
        assert_eq!(
            finding["evidence"]["result"],
            "numerical-screen-not-evaluated"
        );
        assert_eq!(finding["kind"], "openmm_hinge_review");
        assert!(finding["evidence"]["reason"].as_str().is_some());
        assert!(finding["evidence"].get("spectral_radius").is_none());
    }
}

#[test]
fn public_context_api_rejects_spoofed_ids_angles_and_numeric_grammar() {
    let graph = issue_graph();

    for tolerance in ["0", "1", "2", "1e-400", "1e1025"] {
        let invalid = issue_context(tolerance);
        let error =
            analyze_graph_with_openmm_context(&graph, &invalid, &AnalysisOptions::default())
                .unwrap_err()
                .to_string();
        assert!(
            error.contains("tolerance") || error.contains("numeric range"),
            "{tolerance}: {error}"
        );
    }

    let mut mismatched_version = issue_context("0.001");
    mismatched_version.profile.openmm_version = "8.5.1".into();
    assert!(
        analyze_graph_with_openmm_context(&graph, &mismatched_version, &AnalysisOptions::default())
            .unwrap_err()
            .to_string()
            .contains("does not match the graph engine version")
    );

    let mut unsupported_graph_version = graph.clone();
    unsupported_graph_version.source.engine_version = "8.5.1".into();
    let mut unsupported_context_version = issue_context("0.001");
    unsupported_context_version.profile.openmm_version = "8.5.1".into();
    unsupported_context_version
        .profile
        .serialized_openmm_version = "8.5.1".into();
    assert!(
        analyze_graph_with_openmm_context(
            &unsupported_graph_version,
            &unsupported_context_version,
            &AnalysisOptions::default()
        )
        .unwrap_err()
        .to_string()
        .contains("requires declared version 8.5.2")
    );

    let mut mismatched_serialized_version = issue_context("0.001");
    mismatched_serialized_version
        .profile
        .serialized_openmm_version = "8.5.1".into();
    assert!(
        analyze_graph_with_openmm_context(
            &graph,
            &mismatched_serialized_version,
            &AnalysisOptions::default()
        )
        .unwrap_err()
        .to_string()
        .contains("serialized OpenMM version")
    );

    let mut unknown_particle = issue_context("0.001");
    unknown_particle.particles[0].atom_id = 99;
    assert!(
        analyze_graph_with_openmm_context(&graph, &unknown_particle, &AnalysisOptions::default())
            .unwrap_err()
            .to_string()
            .contains("unknown graph atom")
    );

    let mut bad_mass = issue_context("0.001");
    bad_mass.particles[0].mass_dalton = "01".into();
    assert!(
        analyze_graph_with_openmm_context(&graph, &bad_mass, &AnalysisOptions::default())
            .unwrap_err()
            .to_string()
            .contains("normalized non-negative decimal grammar")
    );

    let angle = OpenMmHarmonicAngle {
        atom_ids: [0, 1, 3],
        angle_radians: "2.1".into(),
        force_constant: "0".into(),
    };
    let mut duplicate_angle = issue_context("0.001");
    duplicate_angle.harmonic_angles = vec![angle.clone(), angle];
    assert!(
        analyze_graph_with_openmm_context(&graph, &duplicate_angle, &AnalysisOptions::default())
            .unwrap_err()
            .to_string()
            .contains("duplicate OpenMM harmonic angle")
    );

    let mut repeated_atom = issue_context("0.001");
    repeated_atom.harmonic_angles = vec![OpenMmHarmonicAngle {
        atom_ids: [0, 0, 3],
        angle_radians: "2.1".into(),
        force_constant: "0".into(),
    }];
    assert!(
        analyze_graph_with_openmm_context(&graph, &repeated_atom, &AnalysisOptions::default())
            .unwrap_err()
            .to_string()
            .contains("atoms must be distinct")
    );
}

#[test]
fn bounded_no_risk_result_remains_a_neutral_review_finding() {
    let positions = [
        [-0.087_913_681_500_551_64, 0.482_437_303_562_566, 0.0],
        [0.0, 0.0, 0.0],
        [0.2719, 0.0, 0.0],
        [
            0.567_593_858_036_042_8,
            0.448_958_296_056_732_04,
            0.003_917_999_693_251_443,
        ],
    ];
    let mut graph = issue_graph();
    let mut context = issue_context("0.000001");
    for ((atom, position), context_position) in graph
        .atoms
        .iter_mut()
        .zip(positions)
        .zip(context.positions.iter_mut())
    {
        atom.position_nm = Some(position);
        context_position.position_nm = position;
    }

    let result = result_with_context(&graph, &context);
    let finding = &result["findings"][0];
    assert_eq!(result["summary"]["status"], "warn");
    assert_eq!(result["summary"]["finding_count"], 1);
    assert_eq!(finding["evidence"]["result"], "no-bounded-numerical-risk");
    assert_eq!(finding["kind"], "openmm_hinge_review");
}
