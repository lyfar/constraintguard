use num_rational::BigRational;
use num_traits::{Signed, Zero};
use serde::{Deserialize, Serialize};

use crate::ExactDecimal;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum TriangleClass {
    Feasible,
    Degenerate,
    Impossible,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TriangleCertificate {
    pub class: TriangleClass,
    pub gram_determinant: BigRational,
    pub triangle_margin: BigRational,
}

pub fn classify_triangle(
    a: &ExactDecimal,
    b: &ExactDecimal,
    c: &ExactDecimal,
) -> TriangleCertificate {
    let a = a.rational();
    let b = b.rational();
    let c = c.rational();
    let two = BigRational::from_integer(2.into());
    let a2 = a * a;
    let b2 = b * b;
    let c2 = c * c;
    let off_diagonal = (&a2 + &b2 - c2) / two;
    let determinant = a2 * b2 - &off_diagonal * &off_diagonal;
    let margins = [a + b - c, a + c - b, b + c - a];
    let margin = margins.into_iter().min().expect("three margins");
    let class = if determinant.is_negative() || margin.is_negative() {
        TriangleClass::Impossible
    } else if determinant.is_zero() || margin.is_zero() {
        TriangleClass::Degenerate
    } else {
        TriangleClass::Feasible
    };
    TriangleCertificate {
        class,
        gram_determinant: determinant,
        triangle_margin: margin,
    }
}

#[cfg(test)]
mod tests {
    use std::str::FromStr;

    use num_rational::BigRational;
    use proptest::prelude::*;

    use super::{TriangleClass, classify_triangle};
    use crate::ExactDecimal;

    fn classify(a: &str, b: &str, c: &str) -> TriangleClass {
        classify_triangle(
            &ExactDecimal::from_str(a).unwrap(),
            &ExactDecimal::from_str(b).unwrap(),
            &ExactDecimal::from_str(c).unwrap(),
        )
        .class
    }

    #[test]
    fn covers_required_boundaries() {
        assert_eq!(classify("1", "1", "3"), TriangleClass::Impossible);
        assert_eq!(classify("1", "1", "2"), TriangleClass::Degenerate);
        assert_eq!(classify("2", "3", "4"), TriangleClass::Feasible);
    }

    proptest! {
        #[test]
        fn positive_scale_preserves_class(a in 1_u32..100, b in 1_u32..100, c in 1_u32..100, scale in 1_u32..100) {
            let values = [a, b, c].map(|value| ExactDecimal::from_str(&value.to_string()).unwrap());
            let scaled = [a * scale, b * scale, c * scale]
                .map(|value| ExactDecimal::from_str(&value.to_string()).unwrap());
            prop_assert_eq!(
                classify_triangle(&values[0], &values[1], &values[2]).class,
                classify_triangle(&scaled[0], &scaled[1], &scaled[2]).class
            );
        }

        #[test]
        fn determinant_sign_matches_triangle_margin_for_positive_integers(
            a in 1_u32..100, b in 1_u32..100, c in 1_u32..100
        ) {
            let values = [a, b, c].map(|value| ExactDecimal::from_str(&value.to_string()).unwrap());
            let certificate = classify_triangle(&values[0], &values[1], &values[2]);
            let expected = if a + b < c || a + c < b || b + c < a {
                TriangleClass::Impossible
            } else if a + b == c || a + c == b || b + c == a {
                TriangleClass::Degenerate
            } else {
                TriangleClass::Feasible
            };
            prop_assert_eq!(certificate.class, expected);
            prop_assert_eq!(
                certificate.gram_determinant >= BigRational::from_integer(0.into()),
                expected != TriangleClass::Impossible
            );
        }
    }
}
