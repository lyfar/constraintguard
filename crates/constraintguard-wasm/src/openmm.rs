use std::collections::{BTreeMap, BTreeSet};

use constraintguard_core::{
    Atom, Constraint, ConstraintGraph, OpenMmAnalysisContext, OpenMmAnalysisInput,
    OpenMmHarmonicAngle, OpenMmInputHashes, OpenMmParticle, OpenMmPosition, OpenMmProfile, Source,
};
use quick_xml::{
    Reader,
    events::{BytesStart, Event},
};

use crate::import::{
    MAX_ATOMS, MAX_CONSTRAINTS, MAX_OPENMM_XML_BYTES, MAX_PDB_BYTES, canonical_length,
    consume_decimal_output, require_count, require_size, sha256_hex,
};

#[path = "openmm_pdb.rs"]
mod pdb;
use pdb::{parse_pdb, validate_particle_mapping};

#[derive(Default)]
struct SystemParts {
    serialized_openmm_version: Option<String>,
    particle_masses: Vec<String>,
    constraints: Vec<RawConstraint>,
    harmonic_angles: Vec<RawAngle>,
    root_sections: BTreeSet<String>,
    periodic_vectors: Vec<String>,
    virtual_site_count: usize,
    uses_periodic_boundary_conditions: bool,
    active_force: Option<String>,
    saw_root: bool,
}

struct RawConstraint {
    p1: u64,
    p2: u64,
    distance: String,
}

struct RawAngle {
    atom_ids: [u64; 3],
    angle_radians: String,
    force_constant: String,
}

pub fn import_openmm_graph(
    system_xml: &str,
    pdb: Option<&str>,
    system_name: &str,
    pdb_name: Option<&str>,
    engine_version: &str,
) -> Result<ConstraintGraph, String> {
    require_size(
        system_xml.as_bytes(),
        MAX_OPENMM_XML_BYTES,
        "OpenMM System XML",
    )?;
    if let Some(pdb) = pdb {
        require_size(pdb.as_bytes(), MAX_PDB_BYTES, "PDB")?;
    }
    if system_name.is_empty() {
        return Err("OpenMM System XML filename must not be empty".into());
    }
    if engine_version.is_empty() {
        return Err("OpenMM engine version must not be empty".into());
    }

    let parts = parse_system(system_xml)?;
    let resolved_engine_version = if engine_version == "auto" {
        parts
            .serialized_openmm_version
            .as_deref()
            .unwrap_or("unknown")
    } else {
        engine_version
    };
    let (elements, positions, labels) = match pdb {
        Some(payload) => {
            let parsed = parse_pdb(payload)?;
            if parsed.0.len() != parts.particle_masses.len() {
                return Err(format!(
                    "PDB atom count {} does not match OpenMM particle count {}",
                    parsed.0.len(),
                    parts.particle_masses.len()
                ));
            }
            validate_particle_mapping(&parts.particle_masses, &parsed.0)?;
            parsed
        }
        None => (
            vec!["unknown".into(); parts.particle_masses.len()],
            vec![None; parts.particle_masses.len()],
            vec![None; parts.particle_masses.len()],
        ),
    };

    build_graph(
        system_xml,
        pdb,
        system_name,
        pdb_name,
        resolved_engine_version,
        &parts,
        elements,
        positions,
        labels,
    )
}

#[allow(clippy::too_many_arguments)]
fn build_graph(
    system_xml: &str,
    pdb: Option<&str>,
    system_name: &str,
    pdb_name: Option<&str>,
    engine_version: &str,
    parts: &SystemParts,
    elements: Vec<String>,
    positions: Vec<Option<[f64; 3]>>,
    labels: Vec<Option<String>>,
) -> Result<ConstraintGraph, String> {
    let atoms = elements
        .into_iter()
        .zip(positions)
        .zip(labels)
        .enumerate()
        .map(|(index, ((element, position_nm), label))| Atom {
            id: index as u64,
            element,
            label,
            position_nm,
        })
        .collect();
    let mut decimal_output = 0;
    let mut constraints = Vec::with_capacity(parts.constraints.len());
    for (index, raw) in parts.constraints.iter().enumerate() {
        let original = canonical_length(&raw.distance, 0)?;
        consume_decimal_output(&mut decimal_output, &[original.as_str(), original.as_str()])?;
        constraints.push(Constraint {
            id: format!("openmm-constraint-{index}"),
            atom_ids: [raw.p1, raw.p2],
            normalized_nm: original.clone(),
            original_value: original,
            original_unit: "nm".into(),
        });
    }

    let (payload, name, format_name) = match pdb {
        Some(pdb_payload) => {
            let pdb_name = pdb_name.ok_or_else(|| "PDB filename must not be empty".to_string())?;
            if pdb_name.is_empty() {
                return Err("PDB filename must not be empty".into());
            }
            let mut payload = Vec::with_capacity(system_xml.len() + pdb_payload.len() + 24);
            payload.extend_from_slice(b"OpenMM System XML\0");
            payload.extend_from_slice(system_xml.as_bytes());
            payload.extend_from_slice(b"\0PDB\0");
            payload.extend_from_slice(pdb_payload.as_bytes());
            (
                payload,
                format!("{system_name}+{pdb_name}"),
                "openmm-system-xml+pdb",
            )
        }
        None => (
            system_xml.as_bytes().to_vec(),
            system_name.into(),
            "openmm-system-xml",
        ),
    };
    Ok(ConstraintGraph {
        schema_version: "constraintguard-graph-v0".into(),
        source: Source {
            name,
            format: format_name.into(),
            sha256: sha256_hex(&payload),
            engine: "OpenMM".into(),
            engine_version: engine_version.into(),
        },
        atoms,
        constraints,
    })
}

#[allow(clippy::too_many_arguments)]
pub fn import_openmm_analysis_input(
    system_xml: &str,
    pdb: &str,
    system_name: &str,
    pdb_name: &str,
    openmm_version: &str,
    platform: &str,
    tolerance: &str,
    particle_order_confirmed: bool,
) -> Result<OpenMmAnalysisInput, String> {
    require_size(
        system_xml.as_bytes(),
        MAX_OPENMM_XML_BYTES,
        "OpenMM System XML",
    )?;
    require_size(pdb.as_bytes(), MAX_PDB_BYTES, "PDB")?;
    if !particle_order_confirmed {
        return Err(
            "OpenMM numerical analysis requires an explicit declaration that PDB atom order \
             matches System particle order"
                .into(),
        );
    }
    if system_name.is_empty() || pdb_name.is_empty() {
        return Err("OpenMM System XML and PDB filenames must not be empty".into());
    }
    if openmm_version.is_empty() || platform.is_empty() || tolerance.is_empty() {
        return Err("OpenMM version, platform and tolerance must be declared".into());
    }
    if platform != "Reference" {
        return Err("OpenMM numerical analysis v0 supports only the Reference platform".into());
    }
    if openmm_version != "8.5.2" {
        return Err("OpenMM numerical analysis v0 requires declared version 8.5.2".into());
    }
    let tolerance = canonical_length(tolerance, 0)
        .map_err(|_| "OpenMM tolerance must be strictly between zero and one")?;
    let tolerance_value = tolerance
        .parse::<f64>()
        .map_err(|_| "OpenMM tolerance must be strictly between zero and one")?;
    if tolerance.len() > 128
        || !tolerance_value.is_finite()
        || tolerance_value <= 0.0
        || tolerance_value >= 1.0
    {
        return Err("OpenMM tolerance must be strictly between zero and one".into());
    }
    let parts = parse_system(system_xml)?;
    let serialized_version = parts
        .serialized_openmm_version
        .as_deref()
        .ok_or("OpenMM numerical analysis requires XmlSerializer openmmVersion")?;
    if serialized_version != openmm_version {
        return Err(format!(
            "serialized OpenMM version {serialized_version} does not match declared version \
             {openmm_version}"
        ));
    }
    let (elements, positions, labels) = parse_pdb(pdb)?;
    if positions.len() != parts.particle_masses.len() {
        return Err(format!(
            "PDB atom count {} does not match OpenMM particle count {}",
            positions.len(),
            parts.particle_masses.len()
        ));
    }
    validate_particle_mapping(&parts.particle_masses, &elements)?;
    let graph = build_graph(
        system_xml,
        Some(pdb),
        system_name,
        Some(pdb_name),
        openmm_version,
        &parts,
        elements,
        positions.clone(),
        labels,
    )?;
    let combined_sha256 = graph.source.sha256.clone();
    let analysis_context = OpenMmAnalysisContext {
        schema_version: "constraintguard-openmm-analysis-context-v0".into(),
        input_hashes: OpenMmInputHashes {
            system_sha256: sha256_hex(system_xml.as_bytes()),
            pdb_sha256: sha256_hex(pdb.as_bytes()),
            combined_sha256,
        },
        profile: OpenMmProfile {
            openmm_version: openmm_version.into(),
            serialized_openmm_version: serialized_version.into(),
            platform: platform.into(),
            tolerance,
            inverse_matrix_element_cutoff: "0.02".into(),
        },
        coordinate_mapping: "declared-particle-order".into(),
        particles: parts
            .particle_masses
            .iter()
            .enumerate()
            .map(|(atom_id, mass_dalton)| OpenMmParticle {
                atom_id: atom_id as u64,
                mass_dalton: mass_dalton.clone(),
            })
            .collect(),
        positions: positions
            .into_iter()
            .enumerate()
            .map(|(atom_id, position)| {
                position
                    .map(|position_nm| OpenMmPosition {
                        atom_id: atom_id as u64,
                        position_nm,
                    })
                    .ok_or_else(|| format!("PDB atom {} has no position", atom_id + 1))
            })
            .collect::<Result<_, _>>()?,
        harmonic_angles: parts
            .harmonic_angles
            .iter()
            .map(|angle| OpenMmHarmonicAngle {
                atom_ids: angle.atom_ids,
                angle_radians: angle.angle_radians.clone(),
                force_constant: angle.force_constant.clone(),
            })
            .collect(),
        virtual_site_count: parts.virtual_site_count,
        uses_periodic_boundary_conditions: parts.uses_periodic_boundary_conditions,
    };
    Ok(OpenMmAnalysisInput {
        schema_version: "constraintguard-openmm-analysis-input-v0".into(),
        graph,
        analysis_context,
    })
}

fn parse_system(payload: &str) -> Result<SystemParts, String> {
    let lowercase = payload.to_ascii_lowercase();
    if lowercase.contains("<!doctype") || lowercase.contains("<!entity") {
        return Err("DTD and entity declarations are unsupported".into());
    }
    let mut reader = Reader::from_str(payload);
    reader.config_mut().trim_text(true);
    let mut stack: Vec<String> = Vec::new();
    let mut parts = SystemParts::default();

    loop {
        match reader.read_event() {
            Ok(Event::Start(node)) => {
                handle_element(&node, &stack, &mut parts)?;
                stack.push(name(&node)?);
            }
            Ok(Event::Empty(node)) => {
                handle_element(&node, &stack, &mut parts)?;
                if name(&node)? == "Force" {
                    parts.active_force = None;
                }
            }
            Ok(Event::End(node)) => {
                let closing = std::str::from_utf8(node.name().as_ref())
                    .map_err(|_| "OpenMM XML element names must be UTF-8")?
                    .to_string();
                let opening = stack
                    .pop()
                    .ok_or_else(|| format!("unexpected closing XML element {closing:?}"))?;
                if opening != closing {
                    return Err(format!(
                        "mismatched OpenMM XML elements: opened {opening:?}, closed {closing:?}"
                    ));
                }
                if closing == "Force" {
                    parts.active_force = None;
                }
            }
            Ok(Event::Text(text)) if !text.as_ref().iter().all(u8::is_ascii_whitespace) => {
                let section = stack.get(1).map(String::as_str).unwrap_or("document");
                if !matches!(section, "Forces" | "VirtualSites") {
                    return Err(format!("text content is unsupported in OpenMM {section}"));
                }
            }
            Ok(Event::CData(_)) => {
                let section = stack.get(1).map(String::as_str).unwrap_or("document");
                if !matches!(section, "Forces" | "VirtualSites") {
                    return Err(format!("CDATA is unsupported in OpenMM {section}"));
                }
            }
            Ok(Event::DocType(_)) => return Err("DTD declarations are unsupported".into()),
            Ok(Event::Eof) => break,
            Ok(_) => {}
            Err(error) => return Err(format!("invalid OpenMM System XML: {error}")),
        }
    }
    if !stack.is_empty() {
        return Err("invalid OpenMM System XML: unclosed element".into());
    }
    if !parts.saw_root {
        return Err("invalid OpenMM System XML: no element found".into());
    }
    if !parts.root_sections.contains("Particles") || !parts.root_sections.contains("Constraints") {
        return Err("OpenMM System XML requires Particles and Constraints".into());
    }
    if parts.root_sections.contains("PeriodicBoxVectors")
        && parts.periodic_vectors != ["A", "B", "C"]
    {
        return Err("OpenMM PeriodicBoxVectors requires exactly A, B and C".into());
    }
    require_count(parts.particle_masses.len(), MAX_ATOMS, "OpenMM particle")?;
    require_count(
        parts.constraints.len(),
        MAX_CONSTRAINTS,
        "OpenMM constraint",
    )?;
    for (index, constraint) in parts.constraints.iter().enumerate() {
        if constraint.p1 >= parts.particle_masses.len() as u64
            || constraint.p2 >= parts.particle_masses.len() as u64
        {
            return Err(format!(
                "OpenMM constraint {index} particle index is out of range"
            ));
        }
        if constraint.p1 == constraint.p2 {
            return Err(format!(
                "OpenMM constraint {index} cannot be a self-constraint"
            ));
        }
    }
    Ok(parts)
}

fn handle_element(
    node: &BytesStart<'_>,
    stack: &[String],
    parts: &mut SystemParts,
) -> Result<(), String> {
    let tag = name(node)?;
    match stack.len() {
        0 => {
            if tag != "System" {
                return Err(format!("expected System root, found {tag:?}"));
            }
            if parts.saw_root {
                return Err("OpenMM XML must contain exactly one System root".into());
            }
            parts.saw_root = true;
            parts.serialized_openmm_version = attributes(node)?.get("openmmVersion").cloned();
        }
        1 => {
            if !matches!(
                tag.as_str(),
                "PeriodicBoxVectors" | "Particles" | "Constraints" | "Forces" | "VirtualSites"
            ) {
                return Err(format!("unsupported OpenMM System section: {tag:?}"));
            }
            if !parts.root_sections.insert(tag.clone()) {
                return Err(format!("duplicate OpenMM System section: {tag:?}"));
            }
        }
        _ => match stack.get(1).map(String::as_str) {
            Some("Particles") => {
                if stack.len() != 2 || tag != "Particle" {
                    return Err("unsupported element in OpenMM Particles".into());
                }
                let attrs = attributes(node)?;
                if attrs.keys().map(String::as_str).collect::<Vec<_>>() != ["mass"] {
                    return Err(
                        "OpenMM Particle requires exactly one finite non-negative mass attribute"
                            .into(),
                    );
                }
                let mass = canonical_length(&attrs["mass"], 0).map_err(|_| {
                    "OpenMM Particle mass must be a finite non-negative decimal".to_string()
                })?;
                parts.particle_masses.push(mass);
                require_count(parts.particle_masses.len(), MAX_ATOMS, "OpenMM particle")?;
            }
            Some("Constraints") => {
                if stack.len() != 2 || tag != "Constraint" {
                    return Err("unsupported element in OpenMM Constraints".into());
                }
                let attrs = attributes(node)?;
                let required = ["d", "p1", "p2"];
                if attrs.keys().map(String::as_str).collect::<Vec<_>>() != required {
                    return Err(format!(
                        "OpenMM constraint {} requires exactly attributes {:?}",
                        parts.constraints.len(),
                        required
                    ));
                }
                let index = parts.constraints.len();
                let p1 = attrs["p1"].parse::<u64>().map_err(|_| {
                    format!("OpenMM constraint {index} has invalid particle indices")
                })?;
                let p2 = attrs["p2"].parse::<u64>().map_err(|_| {
                    format!("OpenMM constraint {index} has invalid particle indices")
                })?;
                parts.constraints.push(RawConstraint {
                    p1,
                    p2,
                    distance: attrs["d"].clone(),
                });
                require_count(
                    parts.constraints.len(),
                    MAX_CONSTRAINTS,
                    "OpenMM constraint",
                )?;
            }
            Some("PeriodicBoxVectors") => {
                if stack.len() != 2 || !matches!(tag.as_str(), "A" | "B" | "C") {
                    return Err("unsupported element in OpenMM PeriodicBoxVectors".into());
                }
                let attrs = attributes(node)?;
                let required = ["x", "y", "z"];
                if attrs.keys().map(String::as_str).collect::<Vec<_>>() != required {
                    return Err(format!(
                        "OpenMM periodic box vector {tag} requires exactly x, y and z attributes"
                    ));
                }
                for axis in required {
                    let value = attrs[axis].parse::<f64>().map_err(|_| {
                        format!("OpenMM periodic box vector {tag} has invalid coordinates")
                    })?;
                    if !value.is_finite() {
                        return Err(format!(
                            "OpenMM periodic box vector {tag} coordinates must be finite"
                        ));
                    }
                }
                parts.periodic_vectors.push(tag);
            }
            Some("Forces") => {
                if stack.len() == 2 && tag == "Force" {
                    let attrs = attributes(node)?;
                    let force_type = attrs
                        .get("type")
                        .ok_or_else(|| "OpenMM Force requires a type attribute".to_string())?
                        .clone();
                    parts.uses_periodic_boundary_conditions |=
                        force_uses_periodic(&force_type, &attrs)?;
                    parts.active_force = Some(force_type);
                } else if parts.active_force.as_deref() == Some("HarmonicAngleForce")
                    && stack.len() == 4
                    && stack.get(2).map(String::as_str) == Some("Force")
                    && stack.get(3).map(String::as_str) == Some("Angles")
                    && tag == "Angle"
                {
                    let attrs = attributes(node)?;
                    let required = ["a", "k", "p1", "p2", "p3"];
                    if attrs.keys().map(String::as_str).collect::<Vec<_>>() != required {
                        return Err(format!(
                            "OpenMM HarmonicAngleForce angle requires exactly attributes {required:?}"
                        ));
                    }
                    let parse_atom = |name: &str| {
                        attrs[name]
                            .parse::<u64>()
                            .map_err(|_| "OpenMM harmonic angle has invalid particle indices")
                    };
                    let atom_ids = [parse_atom("p1")?, parse_atom("p2")?, parse_atom("p3")?];
                    if atom_ids
                        .iter()
                        .any(|atom| *atom >= parts.particle_masses.len() as u64)
                    {
                        return Err("OpenMM harmonic angle particle index is out of range".into());
                    }
                    parts.harmonic_angles.push(RawAngle {
                        atom_ids,
                        angle_radians: canonical_length(&attrs["a"], 0)?,
                        force_constant: canonical_length(&attrs["k"], 0)?,
                    });
                }
            }
            Some("VirtualSites") => {
                if stack.len() == 2 {
                    parts.virtual_site_count += 1;
                }
            }
            _ => return Err("OpenMM XML element is outside the System root".into()),
        },
    }
    Ok(())
}

fn force_uses_periodic(
    force_type: &str,
    attributes: &BTreeMap<String, String>,
) -> Result<bool, String> {
    if attributes
        .get("usesPeriodic")
        .is_some_and(|value| value == "1")
    {
        return Ok(true);
    }
    let Some(method) = attributes.get("method") else {
        return Ok(false);
    };
    let method = method
        .parse::<u32>()
        .map_err(|_| format!("OpenMM {force_type} has an invalid periodic method"))?;
    Ok(match force_type {
        "NonbondedForce" => method >= 2,
        "CustomNonbondedForce" => method == 2,
        _ => false,
    })
}

fn attributes(node: &BytesStart<'_>) -> Result<BTreeMap<String, String>, String> {
    let mut values = BTreeMap::new();
    for attribute in node.attributes().with_checks(true) {
        let attribute = attribute.map_err(|error| format!("invalid XML attribute: {error}"))?;
        let key = std::str::from_utf8(attribute.key.as_ref())
            .map_err(|_| "OpenMM XML attribute names must be UTF-8")?
            .to_string();
        let value = std::str::from_utf8(attribute.value.as_ref())
            .map_err(|_| "OpenMM XML attribute values must be UTF-8")?
            .to_string();
        if values.insert(key.clone(), value).is_some() {
            return Err(format!("duplicate XML attribute {key:?}"));
        }
    }
    Ok(values)
}

fn name(node: &BytesStart<'_>) -> Result<String, String> {
    std::str::from_utf8(node.name().as_ref())
        .map(str::to_string)
        .map_err(|_| "OpenMM XML element names must be UTF-8".into())
}

#[cfg(test)]
#[path = "openmm_tests.rs"]
mod tests;
