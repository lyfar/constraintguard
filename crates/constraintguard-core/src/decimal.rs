use std::{fmt, str::FromStr};

use num_bigint::BigInt;
use num_rational::BigRational;
use num_traits::{One, Signed, Zero};
use thiserror::Error;

#[derive(Clone, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub struct ExactDecimal(BigRational);

#[derive(Clone, Debug, Error, Eq, PartialEq)]
pub enum DecimalError {
    #[error("invalid normalized decimal: {0}")]
    Invalid(String),
    #[error("decimal exponent is outside the supported range: {0}")]
    Exponent(String),
}

impl ExactDecimal {
    pub fn rational(&self) -> &BigRational {
        &self.0
    }

    pub fn is_positive(&self) -> bool {
        self.0.is_positive()
    }

    pub fn to_f64(&self) -> Option<f64> {
        use num_traits::ToPrimitive;
        self.0.to_f64().filter(|value| value.is_finite())
    }
}

impl FromStr for ExactDecimal {
    type Err = DecimalError;

    fn from_str(input: &str) -> Result<Self, Self::Err> {
        let (mantissa, exponent_text) = input
            .split_once(['e', 'E'])
            .map_or((input, None), |(m, e)| (m, Some(e)));
        if mantissa.is_empty() || mantissa.starts_with(['+', '-']) {
            return Err(DecimalError::Invalid(input.into()));
        }
        let mut pieces = mantissa.split('.');
        let whole = pieces.next().unwrap_or_default();
        let fraction = pieces.next().unwrap_or_default();
        if pieces.next().is_some()
            || whole.is_empty()
            || !whole.bytes().all(|byte| byte.is_ascii_digit())
            || !fraction.bytes().all(|byte| byte.is_ascii_digit())
            || (mantissa.contains('.') && fraction.is_empty())
            || (whole.len() > 1 && whole.starts_with('0'))
        {
            return Err(DecimalError::Invalid(input.into()));
        }
        let exponent = match exponent_text {
            Some(text) if !text.is_empty() => text
                .parse::<i32>()
                .map_err(|_| DecimalError::Exponent(input.into()))?,
            Some(_) => return Err(DecimalError::Invalid(input.into())),
            None => 0,
        };
        const MAX_EXPONENT: i32 = 10_000;
        if exponent.unsigned_abs() > MAX_EXPONENT as u32 {
            return Err(DecimalError::Exponent(input.into()));
        }
        let digits = format!("{whole}{fraction}");
        let numerator = BigInt::parse_bytes(digits.as_bytes(), 10)
            .ok_or_else(|| DecimalError::Invalid(input.into()))?;
        let scale = i32::try_from(fraction.len())
            .map_err(|_| DecimalError::Exponent(input.into()))?
            - exponent;
        let ten = BigInt::from(10_u8);
        let value = if scale >= 0 {
            BigRational::new(numerator, ten.pow(scale.unsigned_abs()))
        } else {
            BigRational::from_integer(numerator * ten.pow(scale.unsigned_abs()))
        };
        Ok(Self(value))
    }
}

impl fmt::Display for ExactDecimal {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        if self.0.denom().is_one() {
            write!(formatter, "{}", self.0.numer())
        } else {
            write!(formatter, "{}/{}", self.0.numer(), self.0.denom())
        }
    }
}

impl From<BigRational> for ExactDecimal {
    fn from(value: BigRational) -> Self {
        Self(value)
    }
}

impl Default for ExactDecimal {
    fn default() -> Self {
        Self(BigRational::zero())
    }
}

#[cfg(test)]
mod tests {
    use std::str::FromStr;

    use num_bigint::BigInt;
    use num_rational::BigRational;

    use super::ExactDecimal;

    #[test]
    fn parses_decimal_and_scientific_notation_exactly() {
        assert_eq!(
            ExactDecimal::from_str("1.25e-1").unwrap().rational(),
            &BigRational::new(BigInt::from(1), BigInt::from(8))
        );
        assert_eq!(
            ExactDecimal::from_str("125E2").unwrap().rational(),
            &BigRational::from_integer(BigInt::from(12_500))
        );
    }

    #[test]
    fn rejects_non_finite_signed_and_non_normalized_values() {
        for invalid in ["NaN", "inf", "-1", "+1", "01", "1.", ".1", "1e"] {
            assert!(ExactDecimal::from_str(invalid).is_err(), "{invalid}");
        }
    }
}
