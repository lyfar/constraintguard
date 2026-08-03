use sha2::{Digest, Sha256};

pub const MAX_OPENMM_XML_BYTES: usize = 64 * 1024 * 1024;
pub const MAX_PDB_BYTES: usize = 128 * 1024 * 1024;
pub const MAX_LAMMPS_BYTES: usize = 16 * 1024 * 1024;
pub const MAX_ATOMS: usize = 2_000_000;
pub const MAX_CONSTRAINTS: usize = 5_000_000;
pub const MAX_DECIMAL_OUTPUT_CHARS: usize = 1024 * 1024;
const MAX_DECIMAL_CHARS_PER_VALUE: i64 = 1024;
const MAX_COORDINATE_EXPONENT_ABS: i32 = 10_000;

pub fn sha256_hex(payload: &[u8]) -> String {
    format!("{:x}", Sha256::digest(payload))
}

pub fn require_size(payload: &[u8], maximum: usize, label: &str) -> Result<(), String> {
    if payload.len() > maximum {
        return Err(format!(
            "{label} is {} bytes; the browser import limit is {maximum} bytes",
            payload.len()
        ));
    }
    Ok(())
}

pub fn require_count(count: usize, maximum: usize, label: &str) -> Result<(), String> {
    if count > maximum {
        return Err(format!(
            "{label} count {count} exceeds the browser import limit {maximum}"
        ));
    }
    Ok(())
}

pub fn canonical_length(input: &str, scale_power: i32) -> Result<String, String> {
    let input = input.trim();
    let unsigned = input.strip_prefix('+').unwrap_or(input);
    if unsigned.starts_with('-') {
        return Err("length must be a finite non-negative decimal".into());
    }
    let (mantissa, exponent_text) = unsigned
        .split_once(['e', 'E'])
        .map_or((unsigned, None), |(value, exponent)| {
            (value, Some(exponent))
        });
    if mantissa.is_empty() {
        return Err(format!("invalid decimal length: {input:?}"));
    }
    let exponent = match exponent_text {
        Some(text) if !text.is_empty() => text
            .parse::<i32>()
            .map_err(|_| format!("invalid decimal exponent: {input:?}"))?,
        Some(_) => return Err(format!("invalid decimal length: {input:?}")),
        None => 0,
    };
    const MAX_EXPONENT: i32 = 1024;
    if exponent.unsigned_abs() > MAX_EXPONENT as u32 {
        return Err(format!(
            "decimal expansion exceeds the browser import limit: {input:?}"
        ));
    }

    let mut pieces = mantissa.split('.');
    let whole = pieces.next().unwrap_or_default();
    let fraction = pieces.next().unwrap_or_default();
    if pieces.next().is_some()
        || (whole.is_empty() && fraction.is_empty())
        || !whole.bytes().all(|byte| byte.is_ascii_digit())
        || !fraction.bytes().all(|byte| byte.is_ascii_digit())
        || (mantissa.contains('.') && fraction.is_empty())
    {
        return Err(format!("invalid decimal length: {input:?}"));
    }

    let raw_digits = format!("{whole}{fraction}");
    let significant = raw_digits.trim_start_matches('0');
    if significant.is_empty() {
        return Ok("0".into());
    }
    let decimal_position = i64::try_from(whole.len())
        .map_err(|_| "decimal length is too long".to_string())?
        + i64::from(exponent)
        + i64::from(scale_power);
    let total_digits =
        i64::try_from(raw_digits.len()).map_err(|_| "decimal length is too long".to_string())?;
    let expanded_digits = if decimal_position <= 0 {
        1_i64
            .checked_add(decimal_position.unsigned_abs() as i64)
            .and_then(|value| value.checked_add(total_digits))
    } else {
        Some(decimal_position.max(total_digits))
    }
    .ok_or_else(|| "decimal expansion exceeds the browser import limit".to_string())?;
    if expanded_digits > MAX_DECIMAL_CHARS_PER_VALUE {
        return Err("decimal expansion exceeds the browser import limit".into());
    }

    let mut rendered = if decimal_position <= 0 {
        format!(
            "0.{}{}",
            "0".repeat(decimal_position.unsigned_abs() as usize),
            raw_digits
        )
    } else if decimal_position >= total_digits {
        format!(
            "{}{}",
            raw_digits,
            "0".repeat((decimal_position - total_digits) as usize)
        )
    } else {
        let split = decimal_position as usize;
        format!("{}.{}", &raw_digits[..split], &raw_digits[split..])
    };

    if let Some(dot) = rendered.find('.') {
        while rendered.ends_with('0') {
            rendered.pop();
        }
        if rendered.len() == dot + 1 {
            rendered.pop();
        }
    }
    let integer_digits = rendered
        .find('.')
        .map_or(rendered.len(), |position| position);
    let leading_zeros = rendered[..integer_digits]
        .bytes()
        .take_while(|byte| *byte == b'0')
        .count();
    if leading_zeros > 0 && integer_digits > 1 {
        rendered.drain(..leading_zeros.min(integer_digits - 1));
    }
    Ok(rendered)
}

pub fn consume_decimal_output(used: &mut usize, values: &[&str]) -> Result<(), String> {
    let added = values.iter().try_fold(0_usize, |total, value| {
        total
            .checked_add(value.len())
            .ok_or_else(|| "decimal output budget overflow".to_string())
    })?;
    *used = used
        .checked_add(added)
        .ok_or_else(|| "decimal output budget overflow".to_string())?;
    if *used > MAX_DECIMAL_OUTPUT_CHARS {
        return Err(format!(
            "decimal output budget exceeds the browser import limit of {MAX_DECIMAL_OUTPUT_CHARS} characters"
        ));
    }
    Ok(())
}

pub fn parse_coordinate(input: &str, scale_power: i32) -> Result<f64, String> {
    let exponent = signed_decimal_exponent(input)
        .ok_or_else(|| format!("unsupported decimal coordinate: {input:?}"))?;
    let mantissa = input
        .split_once(['e', 'E'])
        .map_or(input, |(value, _)| value);
    // Unit scales are powers of ten. Shift the decimal exponent first so the
    // only binary rounding happens at the final f64 boundary, as in Python.
    let scaled = format!(
        "{mantissa}e{}",
        i64::from(exponent) + i64::from(scale_power)
    );
    let coordinate = scaled
        .parse::<f64>()
        .map_err(|_| format!("unsupported decimal coordinate: {input:?}"))?;
    if !coordinate.is_finite() {
        return Err("coordinate must be finite".into());
    }
    Ok(coordinate)
}

fn signed_decimal_exponent(input: &str) -> Option<i32> {
    let unsigned = input.strip_prefix('-').unwrap_or(input);
    if unsigned.is_empty() || unsigned.starts_with('+') {
        return None;
    }
    let mut exponent_split = unsigned.split(['e', 'E']);
    let mantissa = exponent_split.next().unwrap_or_default();
    let exponent = exponent_split.next();
    if exponent_split.next().is_some() {
        return None;
    }
    let exponent = match exponent {
        Some(text) => {
            let digits = text.strip_prefix(['+', '-']).unwrap_or(text);
            if digits.is_empty() || !digits.bytes().all(|byte| byte.is_ascii_digit()) {
                return None;
            }
            text.parse::<i32>().ok()?
        }
        None => 0,
    };
    if exponent.unsigned_abs() > MAX_COORDINATE_EXPONENT_ABS as u32 {
        return None;
    }
    let mut pieces = mantissa.split('.');
    let whole = pieces.next().unwrap_or_default();
    let fraction = pieces.next();
    if pieces.next().is_some() {
        return None;
    }
    if let Some(fraction) = fraction
        && (fraction.is_empty() || !fraction.bytes().all(|byte| byte.is_ascii_digit()))
    {
        return None;
    }
    let valid_whole = whole == "0"
        || (!whole.is_empty()
            && whole.as_bytes()[0].is_ascii_digit()
            && whole.as_bytes()[0] != b'0'
            && whole.bytes().all(|byte| byte.is_ascii_digit()));
    if !(valid_whole || whole.is_empty() && fraction.is_some()) {
        return None;
    }
    Some(exponent)
}

pub fn unit_scale_power(unit: &str) -> Result<i32, String> {
    match unit {
        "nm" | "nanometer" | "nanometers" => Ok(0),
        "angstrom" | "angstroms" | "Å" => Ok(-1),
        "pm" | "picometer" | "picometers" => Ok(-3),
        _ => Err(format!("unsupported length unit: {unit:?}")),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        canonical_length, consume_decimal_output, parse_coordinate, require_count, require_size,
    };

    #[test]
    fn canonicalizes_and_scales_decimal_lengths() {
        assert_eq!(canonical_length(".10", 0).unwrap(), "0.1");
        assert_eq!(canonical_length("250", -3).unwrap(), "0.25");
        assert_eq!(canonical_length("1.25e2", -1).unwrap(), "12.5");
        assert_eq!(canonical_length("000.000", 0).unwrap(), "0");
    }

    #[test]
    fn rejects_negative_non_finite_and_unbounded_decimals() {
        for value in ["-1", "NaN", "inf", "1.", "1e", "1e10001"] {
            assert!(canonical_length(value, 0).is_err(), "{value}");
        }
    }

    #[test]
    fn coordinates_follow_the_bounded_python_grammar() {
        for value in ["0", "-0", ".5", "-.5", "1e2", "-1.25E-2"] {
            assert!(parse_coordinate(value, -1).is_ok(), "{value}");
        }
        for value in ["01", "-01", "+0", "+1", "1.", "NaN", "1e10000", "1e-10001"] {
            assert!(parse_coordinate(value, -1).is_err(), "{value}");
        }
    }

    #[test]
    fn scales_decimal_coordinates_before_the_f64_boundary() {
        assert_eq!(parse_coordinate("2.4e-323", -1).unwrap(), 0.0);
        assert_eq!(parse_coordinate("1e-10000", -1).unwrap(), 0.0);
        assert_eq!(
            parse_coordinate("1.7976931348623157e309", -1).unwrap(),
            f64::MAX
        );
        assert_eq!(
            parse_coordinate("1.23456789012345678901234567895", -1).unwrap(),
            0.123_456_789_012_345_68
        );
    }

    #[test]
    fn aggregate_decimal_output_is_bounded() {
        let mut used = 0;
        assert!(consume_decimal_output(&mut used, &["1", "0.1"]).is_ok());
        let large = "1".repeat(super::MAX_DECIMAL_OUTPUT_CHARS);
        assert!(consume_decimal_output(&mut used, &[&large]).is_err());
    }

    #[test]
    fn byte_and_count_limits_are_inclusive_and_fail_closed() {
        assert!(require_size(b"123", 3, "fixture").is_ok());
        assert!(
            require_size(b"1234", 3, "fixture")
                .unwrap_err()
                .contains("limit")
        );
        assert!(require_count(3, 3, "atom").is_ok());
        assert!(require_count(4, 3, "atom").unwrap_err().contains("limit"));
    }
}
