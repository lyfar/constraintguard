use std::{collections::BTreeSet, str::FromStr};

use serde::{Deserialize, Serialize};

use crate::{ConstraintGraph, ExactDecimal};

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct OpenMmAnalysisContext {
    pub schema_version: String,
    pub input_hashes: OpenMmInputHashes,
    pub profile: OpenMmProfile,
    pub coordinate_mapping: String,
    pub particles: Vec<OpenMmParticle>,
    pub positions: Vec<OpenMmPosition>,
    pub harmonic_angles: Vec<OpenMmHarmonicAngle>,
    pub virtual_site_count: usize,
    pub uses_periodic_boundary_conditions: bool,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct OpenMmInputHashes {
    pub system_sha256: String,
    pub pdb_sha256: String,
    pub combined_sha256: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct OpenMmProfile {
    pub openmm_version: String,
    pub serialized_openmm_version: String,
    pub platform: String,
    pub tolerance: String,
    pub inverse_matrix_element_cutoff: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct OpenMmParticle {
    pub atom_id: u64,
    pub mass_dalton: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct OpenMmPosition {
    pub atom_id: u64,
    pub position_nm: [f64; 3],
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct OpenMmHarmonicAngle {
    pub atom_ids: [u64; 3],
    pub angle_radians: String,
    pub force_constant: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct OpenMmAnalysisInput {
    pub schema_version: String,
    pub graph: ConstraintGraph,
    pub analysis_context: OpenMmAnalysisContext,
}

pub(super) fn validate_context(
    graph: &ConstraintGraph,
    context: &OpenMmAnalysisContext,
) -> Result<(), String> {
    if context.schema_version != "constraintguard-openmm-analysis-context-v0" {
        return Err(format!(
            "unsupported OpenMM analysis context schema version: {}",
            context.schema_version
        ));
    }
    for (label, hash) in [
        ("system", &context.input_hashes.system_sha256),
        ("PDB", &context.input_hashes.pdb_sha256),
        ("combined", &context.input_hashes.combined_sha256),
    ] {
        if hash.len() != 64
            || !hash
                .bytes()
                .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        {
            return Err(format!(
                "{label} SHA-256 must be 64 lowercase hexadecimal digits"
            ));
        }
    }
    if context.input_hashes.combined_sha256 != graph.source.sha256 {
        return Err("OpenMM analysis context does not match the graph source hash".into());
    }
    if !matches!(
        context.coordinate_mapping.as_str(),
        "declared-particle-order" | "unverified-particle-order"
    ) {
        return Err("unsupported OpenMM coordinate-mapping declaration".into());
    }
    if context.profile.openmm_version.is_empty() || context.profile.platform.is_empty() {
        return Err("OpenMM version and platform must not be empty".into());
    }
    if graph.source.engine_version != context.profile.openmm_version {
        return Err(
            "OpenMM analysis-context version does not match the graph engine version".into(),
        );
    }
    if context.profile.openmm_version != super::PINNED_OPENMM_VERSION {
        return Err("OpenMM numerical analysis requires declared version 8.5.2".into());
    }
    if context.profile.serialized_openmm_version != context.profile.openmm_version {
        return Err(
            "serialized OpenMM version does not match the declared analysis version".into(),
        );
    }
    let tolerance = bounded_decimal(&context.profile.tolerance, false, "OpenMM tolerance")?;
    if tolerance >= 1.0 {
        return Err("OpenMM tolerance must be strictly between zero and one".into());
    }
    bounded_decimal(
        &context.profile.inverse_matrix_element_cutoff,
        true,
        "OpenMM inverse-matrix cutoff",
    )?;

    let graph_atom_ids = graph
        .atoms
        .iter()
        .map(|atom| atom.id)
        .collect::<BTreeSet<_>>();
    unique_ids(
        context.particles.iter().map(|particle| particle.atom_id),
        "particle mass",
    )?;
    unique_ids(
        context.positions.iter().map(|position| position.atom_id),
        "position",
    )?;
    for particle in &context.particles {
        if !graph_atom_ids.contains(&particle.atom_id) {
            return Err(format!(
                "OpenMM particle mass refers to unknown graph atom {}",
                particle.atom_id
            ));
        }
        bounded_decimal(
            &particle.mass_dalton,
            true,
            &format!("OpenMM particle {} mass", particle.atom_id),
        )?;
    }
    for position in &context.positions {
        if !graph_atom_ids.contains(&position.atom_id) {
            return Err(format!(
                "OpenMM position refers to unknown graph atom {}",
                position.atom_id
            ));
        }
        if position.position_nm.iter().any(|value| !value.is_finite()) {
            return Err(format!(
                "OpenMM position for atom {} must be finite",
                position.atom_id
            ));
        }
    }
    if context.virtual_site_count > graph.atoms.len() {
        return Err("OpenMM virtual-site count exceeds the particle count".into());
    }
    let mut angles = BTreeSet::new();
    for angle in &context.harmonic_angles {
        if angle
            .atom_ids
            .iter()
            .any(|atom| !graph_atom_ids.contains(atom))
        {
            return Err("OpenMM harmonic angle refers to an unknown graph atom".into());
        }
        if angle.atom_ids[0] == angle.atom_ids[1]
            || angle.atom_ids[0] == angle.atom_ids[2]
            || angle.atom_ids[1] == angle.atom_ids[2]
        {
            return Err("OpenMM harmonic angle atoms must be distinct".into());
        }
        let outer = if angle.atom_ids[0] < angle.atom_ids[2] {
            (angle.atom_ids[0], angle.atom_ids[2])
        } else {
            (angle.atom_ids[2], angle.atom_ids[0])
        };
        if !angles.insert((outer.0, angle.atom_ids[1], outer.1)) {
            return Err("duplicate OpenMM harmonic angle".into());
        }
        let angle_value =
            bounded_decimal(&angle.angle_radians, true, "OpenMM harmonic angle radians")?;
        if angle_value > std::f64::consts::PI {
            return Err("OpenMM harmonic angle must be at most pi radians".into());
        }
        bounded_decimal(
            &angle.force_constant,
            true,
            "OpenMM harmonic angle force constant",
        )?;
    }
    Ok(())
}

fn unique_ids(ids: impl Iterator<Item = u64>, label: &str) -> Result<(), String> {
    let mut seen = BTreeSet::new();
    for id in ids {
        if !seen.insert(id) {
            return Err(format!("duplicate OpenMM {label} atom id: {id}"));
        }
    }
    Ok(())
}

fn bounded_decimal(value: &str, allow_zero: bool, label: &str) -> Result<f64, String> {
    if value.len() > 128 {
        return Err(format!("{label} exceeds the bounded decimal length"));
    }
    let parsed = ExactDecimal::from_str(value)
        .map_err(|_| format!("{label} must use the normalized non-negative decimal grammar"))?;
    let number = parsed
        .to_f64()
        .filter(|number| number.is_finite())
        .ok_or_else(|| format!("{label} is outside the finite numeric range"))?;
    if number < 0.0 || (!allow_zero && number == 0.0) {
        return Err(format!(
            "{label} must be {}",
            if allow_zero {
                "non-negative"
            } else {
                "positive"
            }
        ));
    }
    Ok(number)
}
