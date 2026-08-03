use std::collections::BTreeSet;

use constraintguard_core::{Atom, Constraint, ConstraintGraph, Source};
use serde::Deserialize;

use crate::import::{
    MAX_ATOMS, MAX_CONSTRAINTS, MAX_LAMMPS_BYTES, canonical_length, consume_decimal_output,
    parse_coordinate, require_count, require_size, sha256_hex, unit_scale_power,
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Fixture {
    format: String,
    engine_version: String,
    unit_style: String,
    atoms: Vec<FixtureAtom>,
    constraints: Vec<FixtureConstraint>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FixtureAtom {
    id: u64,
    element: String,
    label: Option<String>,
    position: Option<[String; 3]>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FixtureConstraint {
    id: String,
    atom_ids: [u64; 2],
    value: String,
    unit: Option<String>,
}

pub fn import_lammps_graph(payload: &str, name: &str) -> Result<ConstraintGraph, String> {
    require_size(
        payload.as_bytes(),
        MAX_LAMMPS_BYTES,
        "LAMMPS constraint fixture",
    )?;
    if name.is_empty() {
        return Err("LAMMPS fixture filename must not be empty".into());
    }
    let fixture: Fixture = serde_json::from_str(payload)
        .map_err(|error| format!("invalid LAMMPS constraint fixture JSON: {error}"))?;
    if fixture.format != "lammps-constraint-fixture-v0" {
        return Err(format!(
            "unsupported LAMMPS fixture format: {:?}",
            fixture.format
        ));
    }
    if fixture.engine_version.is_empty() {
        return Err("LAMMPS engine_version must not be empty".into());
    }
    let default_unit = match fixture.unit_style.as_str() {
        "real" | "metal" => "angstrom",
        "nano" => "nm",
        other => return Err(format!("unsupported LAMMPS unit style: {other:?}")),
    };
    require_count(fixture.atoms.len(), MAX_ATOMS, "LAMMPS atom")?;
    require_count(
        fixture.constraints.len(),
        MAX_CONSTRAINTS,
        "LAMMPS constraint",
    )?;

    let mut atom_ids = BTreeSet::new();
    let mut atoms = Vec::with_capacity(fixture.atoms.len());
    for (index, raw) in fixture.atoms.into_iter().enumerate() {
        if !atom_ids.insert(raw.id) {
            return Err(format!("duplicate LAMMPS atom id: {}", raw.id));
        }
        if raw.element.is_empty() {
            return Err(format!(
                "LAMMPS atom {index} element must be a non-empty string"
            ));
        }
        let position_nm = raw
            .position
            .map(|coordinates| {
                let mut output = [0.0; 3];
                for (axis, coordinate) in coordinates.into_iter().enumerate() {
                    if coordinate.trim() != coordinate {
                        return Err(format!(
                            "LAMMPS atom {index} position contains surrounding whitespace"
                        ));
                    }
                    output[axis] =
                        parse_coordinate(&coordinate, unit_scale_power(default_unit)?)
                            .map_err(|error| format!("LAMMPS atom {index} position: {error}"))?;
                }
                Ok(output)
            })
            .transpose()?;
        atoms.push(Atom {
            id: raw.id,
            element: raw.element,
            label: raw.label,
            position_nm,
        });
    }

    let mut constraint_ids = BTreeSet::new();
    let mut constraints = Vec::with_capacity(fixture.constraints.len());
    let mut decimal_output = 0;
    for (index, raw) in fixture.constraints.into_iter().enumerate() {
        if raw.id.is_empty() {
            return Err(format!(
                "LAMMPS constraint {index} id must be a non-empty string"
            ));
        }
        if !constraint_ids.insert(raw.id.clone()) {
            return Err(format!("duplicate LAMMPS constraint id: {:?}", raw.id));
        }
        if raw.atom_ids[0] == raw.atom_ids[1]
            || raw
                .atom_ids
                .iter()
                .any(|atom_id| !atom_ids.contains(atom_id))
        {
            return Err(format!(
                "LAMMPS constraint {index} references unknown atom ids or is a self-constraint"
            ));
        }
        let unit = raw.unit.unwrap_or_else(|| default_unit.into());
        let scale = unit_scale_power(&unit)?;
        let original = canonical_length(&raw.value, 0)?;
        let normalized_nm = canonical_length(&raw.value, scale)?;
        consume_decimal_output(
            &mut decimal_output,
            &[original.as_str(), normalized_nm.as_str()],
        )?;
        constraints.push(Constraint {
            id: raw.id,
            atom_ids: raw.atom_ids,
            original_value: original,
            original_unit: unit,
            normalized_nm,
        });
    }

    Ok(ConstraintGraph {
        schema_version: "constraintguard-graph-v0".into(),
        source: Source {
            name: name.into(),
            format: "lammps-constraint-fixture-v0".into(),
            sha256: sha256_hex(payload.as_bytes()),
            engine: "LAMMPS".into(),
            engine_version: fixture.engine_version,
        },
        atoms,
        constraints,
    })
}

#[cfg(test)]
mod tests {
    use super::import_lammps_graph;

    const FIXTURE: &str = include_str!("../../../fixtures/lammps/two-bond-real.constraint.json");

    #[test]
    fn imports_bounded_lammps_fixture() {
        let graph = import_lammps_graph(FIXTURE, "two-bond.constraint.json").unwrap();
        assert_eq!(graph.atoms[1].position_nm, Some([-0.1, 0.0, 0.0]));
        assert_eq!(graph.constraints[0].normalized_nm, "0.1");
        assert_eq!(graph.source.engine, "LAMMPS");
        assert_eq!(
            graph.source.sha256,
            "4dcc2fc526998236b818827d88d86145e27ea312c0aff36281d2079ebb8f45bb"
        );
    }

    #[test]
    fn rejects_general_lammps_grammar_and_unknown_atoms() {
        let extra = FIXTURE.replacen("\"format\":", "\"command\":\"run 1\",\"format\":", 1);
        assert!(import_lammps_graph(&extra, "bad.json").is_err());
        let unknown = FIXTURE.replacen("\"atom_ids\": [0, 1]", "\"atom_ids\": [0, 99]", 1);
        assert!(
            import_lammps_graph(&unknown, "bad.json")
                .unwrap_err()
                .contains("unknown atom")
        );
    }

    #[test]
    fn coordinate_grammar_matches_the_python_adapter() {
        for accepted in ["0", "-0", ".5", "-.5", "1e2", "-1.25E-2"] {
            let candidate = FIXTURE.replacen(
                "\"0.0\", \"0.0\", \"0.0\"",
                &format!("\"{accepted}\", \"0.0\", \"0.0\""),
                1,
            );
            assert!(
                import_lammps_graph(&candidate, "coordinate.json").is_ok(),
                "{accepted}"
            );
        }
        for rejected in ["01", "+1", "1.", "NaN", "1e10000"] {
            let candidate = FIXTURE.replacen(
                "\"0.0\", \"0.0\", \"0.0\"",
                &format!("\"{rejected}\", \"0.0\", \"0.0\""),
                1,
            );
            assert!(
                import_lammps_graph(&candidate, "coordinate.json").is_err(),
                "{rejected}"
            );
        }
    }
}
