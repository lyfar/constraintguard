use crate::import::{MAX_ATOMS, canonical_length, require_count};

type PdbAtoms = (Vec<String>, Vec<Option<[f64; 3]>>, Vec<Option<String>>);

pub(super) fn validate_particle_mapping(
    masses: &[String],
    elements: &[String],
) -> Result<(), String> {
    for (index, (mass, element)) in masses.iter().zip(elements).enumerate() {
        let mass = mass.parse::<f64>().map_err(|_| {
            format!("OpenMM particle {index} mass cannot be represented for PDB mapping")
        })?;
        let reference = reference_atomic_mass(element).ok_or_else(|| {
            format!(
                "PDB/OpenMM mass-element mapping cannot validate particle {index}: unsupported \
                 element {element:?}. Use XML-only exact analysis or a same-topology PDB with \
                 standard compatible masses"
            )
        })?;
        let tolerance = (reference * 0.02).max(0.25);
        if (mass - reference).abs() > tolerance {
            return Err(format!(
                "PDB/OpenMM mass-element mapping mismatch at particle {index}: System mass {mass} \
                 is incompatible with PDB element {element:?}. Use XML-only exact analysis or a \
                 same-topology PDB with standard compatible masses"
            ));
        }
    }
    Ok(())
}

fn reference_atomic_mass(element: &str) -> Option<f64> {
    match element.to_ascii_uppercase().as_str() {
        "H" => Some(1.008),
        "B" => Some(10.81),
        "C" => Some(12.011),
        "N" => Some(14.007),
        "O" => Some(15.999),
        "F" => Some(18.998),
        "NA" => Some(22.990),
        "MG" => Some(24.305),
        "SI" => Some(28.085),
        "P" => Some(30.974),
        "S" => Some(32.06),
        "CL" => Some(35.45),
        "K" => Some(39.098),
        "CA" => Some(40.078),
        "V" => Some(50.942),
        "MN" => Some(54.938),
        "FE" => Some(55.845),
        "CO" => Some(58.933),
        "NI" => Some(58.693),
        "CU" => Some(63.546),
        "ZN" => Some(65.38),
        "SE" => Some(78.971),
        "BR" => Some(79.904),
        "I" => Some(126.904),
        _ => None,
    }
}

pub(super) fn parse_pdb(payload: &str) -> Result<PdbAtoms, String> {
    if !payload.is_ascii() {
        return Err("PDB input must be ASCII".into());
    }
    let mut elements = Vec::new();
    let mut positions = Vec::new();
    let mut labels = Vec::new();
    let mut saw_model = false;
    let mut ended_model = false;
    for (line_index, raw_line) in payload.lines().enumerate() {
        let line = raw_line.strip_suffix('\r').unwrap_or(raw_line);
        let record = line.get(..6).unwrap_or(line).trim();
        if record == "MODEL" {
            if saw_model || !elements.is_empty() {
                return Err("multiple PDB models are unsupported".into());
            }
            saw_model = true;
            continue;
        }
        if record == "ENDMDL" {
            ended_model = true;
            continue;
        }
        if !matches!(record, "ATOM" | "HETATM") {
            continue;
        }
        if ended_model {
            return Err("PDB atom records after ENDMDL are unsupported".into());
        }
        if line.len() < 78 {
            return Err(format!(
                "PDB atom line {} must include the element column",
                line_index + 1
            ));
        }
        let element = line[76..78].trim();
        if element.is_empty() {
            return Err(format!(
                "PDB atom line {} has no explicit element",
                line_index + 1
            ));
        }
        let serial = line[6..11]
            .trim()
            .parse::<usize>()
            .map_err(|_| format!("PDB atom line {} has an invalid serial", line_index + 1))?;
        if serial != elements.len() + 1 {
            return Err(format!(
                "PDB atom line {} serial must equal OpenMM particle index plus one",
                line_index + 1
            ));
        }
        if line.as_bytes()[16] != b' ' {
            return Err(format!(
                "PDB atom line {} has an ambiguous alternate location",
                line_index + 1
            ));
        }
        let mut position = [0.0; 3];
        for (axis, (start, end)) in [(30, 38), (38, 46), (46, 54)].into_iter().enumerate() {
            let normalized = canonical_length(line[start..end].trim(), -1)
                .map_err(|_| format!("PDB atom line {} has invalid coordinates", line_index + 1))?;
            position[axis] = normalized
                .parse::<f64>()
                .map_err(|_| format!("PDB atom line {} has invalid coordinates", line_index + 1))?;
            if !position[axis].is_finite() {
                return Err(format!(
                    "PDB atom line {} coordinates must be finite",
                    line_index + 1
                ));
            }
        }
        elements.push(element.to_string());
        positions.push(Some(position));
        let atom_name = line[12..16].trim().to_string().or_else_index(serial);
        let residue = format!(
            "{}{}{}",
            line[17..20].trim(),
            line[22..26].trim(),
            line[26..27].trim()
        );
        let mut identity = String::new();
        for component in [line[21..22].trim(), residue.as_str(), atom_name.as_str()] {
            if component.is_empty() {
                continue;
            }
            if !identity.is_empty() {
                identity.push(':');
            }
            identity.push_str(component);
        }
        labels.push(Some(identity));
        require_count(elements.len(), MAX_ATOMS, "PDB atom")?;
    }
    if elements.is_empty() {
        return Err("PDB input contains no ATOM or HETATM records".into());
    }
    Ok((elements, positions, labels))
}

trait LabelFallback {
    fn or_else_index(self, index: usize) -> String;
}

impl LabelFallback for String {
    fn or_else_index(self, index: usize) -> String {
        if self.is_empty() {
            index.to_string()
        } else {
            self
        }
    }
}
