use nalgebra::{SMatrix, linalg::Schur};

use super::{
    Matrix, PINNED_ELEMENT_CUTOFF, SIZE, Vector,
    linalg::{dot, identity, inverse, matvec, sub},
};

const FINITE_DIFFERENCE_RELATIVE_STEP: f64 = 1e-6;
const SCHUR_EPSILON: f64 = 1e-14;
const SCHUR_MAX_ITERATIONS: usize = 512;

type Positions = [[f64; 3]; 4];
type Basis = [[[f64; SIZE]; 3]; 4];
type SpectralEvidence = ([[f64; 2]; SIZE], [f64; 2], f64, f64);

pub(super) struct NumericalEvidence {
    pub(super) initial_max_relative_error: f64,
    pub(super) static_matrix: Matrix,
    pub(super) preconditioner: Matrix,
    pub(super) raw_correction: Vector,
    pub(super) jacobian: Matrix,
    pub(super) eigenvalues: [[f64; 2]; SIZE],
    pub(super) dominant_eigenvalue: [f64; 2],
    pub(super) spectral_radius: f64,
    pub(super) schur_backward_error: f64,
    pub(super) finite_difference_max_abs_error: f64,
    pub(super) finite_difference_step: f64,
    pub(super) cutoff_zeroed_entry_count: usize,
}

pub(super) fn numerical_evidence(
    masses: &[f64; 4],
    positions: &Positions,
    constraints: &[([usize; 2], f64); SIZE],
) -> Result<NumericalEvidence, String> {
    let inverse_masses = masses.map(|mass| 1.0 / mass);
    let static_matrix = static_coupling(constraints, &inverse_masses);
    let static_inverse = inverse(static_matrix).ok_or_else(|| {
        "The pinned static CCMA coupling matrix is singular or non-finite.".to_string()
    })?;
    let (preconditioner, cutoff_zeroed_entry_count) =
        reference_preconditioner(static_inverse, constraints);
    let basis = correction_basis(positions, constraints, &inverse_masses);
    let parameters = [0.0; SIZE];
    let (raw_correction, correction_jacobian) =
        raw_correction_and_jacobian(parameters, positions, &basis, constraints, &inverse_masses)?;
    let jacobian = add(identity(), multiply(preconditioner, correction_jacobian));
    let (finite_difference_max_abs_error, finite_difference_step) = finite_difference_error(
        jacobian,
        parameters,
        positions,
        &basis,
        constraints,
        &inverse_masses,
        preconditioner,
    )?;
    let (eigenvalues, dominant_eigenvalue, spectral_radius, schur_backward_error) =
        schur_evidence(jacobian)?;

    Ok(NumericalEvidence {
        initial_max_relative_error: 0.0,
        static_matrix,
        preconditioner,
        raw_correction,
        jacobian,
        eigenvalues,
        dominant_eigenvalue,
        spectral_radius,
        schur_backward_error,
        finite_difference_max_abs_error,
        finite_difference_step,
        cutoff_zeroed_entry_count,
    })
}

fn static_coupling(constraints: &[([usize; 2], f64); SIZE], inverse_masses: &[f64; 4]) -> Matrix {
    let mut matrix = identity();
    for row in 0..SIZE {
        let ([row_a, row_b], row_distance) = constraints[row];
        for column in 0..SIZE {
            if row == column {
                continue;
            }
            let ([col_a, col_b], col_distance) = constraints[column];
            let Some(shared) = shared_atom([row_a, row_b], [col_a, col_b]) else {
                continue;
            };
            let row_outer = if row_a == shared { row_b } else { row_a };
            let col_outer = if col_a == shared { col_b } else { col_a };
            let Some(closing) = constraint_distance(constraints, row_outer, col_outer) else {
                continue;
            };
            let row_scale =
                inverse_masses[shared] / (inverse_masses[row_a] + inverse_masses[row_b]);
            matrix[row][column] = row_scale
                * (row_distance.mul_add(row_distance, col_distance * col_distance)
                    - closing * closing)
                / (2.0 * row_distance * col_distance);
        }
    }
    matrix
}

fn reference_preconditioner(
    static_inverse: Matrix,
    constraints: &[([usize; 2], f64); SIZE],
) -> (Matrix, usize) {
    let mut zeroed = 0;
    let matrix = std::array::from_fn(|row| {
        std::array::from_fn(|column| {
            let value = static_inverse[row][column] * constraints[column].1 / constraints[row].1;
            if value.abs() <= PINNED_ELEMENT_CUTOFF {
                if value != 0.0 {
                    zeroed += 1;
                }
                0.0
            } else {
                value
            }
        })
    });
    (matrix, zeroed)
}

fn correction_basis(
    anchors: &Positions,
    constraints: &[([usize; 2], f64); SIZE],
    inverse_masses: &[f64; 4],
) -> Basis {
    let mut basis = [[[0.0; SIZE]; 3]; 4];
    for (column, ([left, right], _)) in constraints.iter().enumerate() {
        let anchor = sub(anchors[*left], anchors[*right]);
        for axis in 0..3 {
            basis[*left][axis][column] += inverse_masses[*left] * anchor[axis];
            basis[*right][axis][column] -= inverse_masses[*right] * anchor[axis];
        }
    }
    basis
}

fn raw_correction_and_jacobian(
    parameters: Vector,
    anchors: &Positions,
    basis: &Basis,
    constraints: &[([usize; 2], f64); SIZE],
    inverse_masses: &[f64; 4],
) -> Result<(Vector, Matrix), String> {
    let current_positions = positions_at(parameters, anchors, basis);
    let mut raw = [0.0; SIZE];
    let mut jacobian = [[0.0; SIZE]; SIZE];
    for (row, ([left, right], distance)) in constraints.iter().enumerate() {
        let anchor = sub(anchors[*left], anchors[*right]);
        let current = sub(current_positions[*left], current_positions[*right]);
        let projection = dot(current, anchor);
        if !projection.is_finite() || projection <= 0.0 {
            return Err("A frozen Reference anchor projection is not strictly positive.".into());
        }
        let residual = dot(current, current) - distance * distance;
        let reduced_mass = 0.5 / (inverse_masses[*left] + inverse_masses[*right]);
        raw[row] = -reduced_mass * residual / projection;
        for column in 0..SIZE {
            let derivative = std::array::from_fn(|axis| {
                basis[*left][axis][column] - basis[*right][axis][column]
            });
            let residual_derivative = 2.0 * dot(current, derivative);
            let projection_derivative = dot(derivative, anchor);
            jacobian[row][column] = -reduced_mass
                * (residual_derivative * projection - residual * projection_derivative)
                / (projection * projection);
        }
    }
    if !raw.into_iter().all(f64::is_finite) || !jacobian.into_iter().flatten().all(f64::is_finite) {
        return Err("The frozen Reference correction derivative is non-finite.".into());
    }
    Ok((raw, jacobian))
}

fn finite_difference_error(
    analytic: Matrix,
    parameters: Vector,
    anchors: &Positions,
    basis: &Basis,
    constraints: &[([usize; 2], f64); SIZE],
    inverse_masses: &[f64; 4],
    preconditioner: Matrix,
) -> Result<(f64, f64), String> {
    let maximum_inverse_mass = inverse_masses.iter().copied().fold(0.0_f64, f64::max);
    let step = FINITE_DIFFERENCE_RELATIVE_STEP / maximum_inverse_mass;
    if !step.is_finite() || step <= 0.0 {
        return Err("The finite-difference validation step is invalid.".into());
    }
    let mut maximum = 0.0_f64;
    for column in 0..SIZE {
        let mut plus = parameters;
        let mut minus = parameters;
        plus[column] += step;
        minus[column] -= step;
        let plus_value = first_sweep_map(
            plus,
            anchors,
            basis,
            constraints,
            inverse_masses,
            preconditioner,
        )?;
        let minus_value = first_sweep_map(
            minus,
            anchors,
            basis,
            constraints,
            inverse_masses,
            preconditioner,
        )?;
        for row in 0..SIZE {
            let numerical = (plus_value[row] - minus_value[row]) / (2.0 * step);
            if !numerical.is_finite() {
                return Err("The finite-difference Jacobian validation is non-finite.".into());
            }
            maximum = maximum.max((numerical - analytic[row][column]).abs());
        }
    }
    Ok((maximum, step))
}

fn first_sweep_map(
    parameters: Vector,
    anchors: &Positions,
    basis: &Basis,
    constraints: &[([usize; 2], f64); SIZE],
    inverse_masses: &[f64; 4],
    preconditioner: Matrix,
) -> Result<Vector, String> {
    let current = positions_at(parameters, anchors, basis);
    let mut raw = [0.0; SIZE];
    for (row, ([left, right], distance)) in constraints.iter().enumerate() {
        let anchor = sub(anchors[*left], anchors[*right]);
        let displacement = sub(current[*left], current[*right]);
        let projection = dot(displacement, anchor);
        if !projection.is_finite() || projection == 0.0 {
            return Err("A perturbed Reference anchor projection is zero or non-finite.".into());
        }
        let reduced_mass = 0.5 / (inverse_masses[*left] + inverse_masses[*right]);
        raw[row] =
            reduced_mass * (distance * distance - dot(displacement, displacement)) / projection;
    }
    Ok(add_vector(parameters, matvec(preconditioner, raw)))
}

fn positions_at(parameters: Vector, anchors: &Positions, basis: &Basis) -> Positions {
    std::array::from_fn(|atom| {
        std::array::from_fn(|axis| {
            anchors[atom][axis]
                + (0..SIZE)
                    .map(|column| basis[atom][axis][column] * parameters[column])
                    .sum::<f64>()
        })
    })
}

fn schur_evidence(jacobian: Matrix) -> Result<SpectralEvidence, String> {
    if !jacobian.into_iter().flatten().all(f64::is_finite) {
        return Err("The first-sweep Jacobian is non-finite.".into());
    }
    let matrix = SMatrix::<f64, SIZE, SIZE>::from_fn(|row, column| jacobian[row][column]);
    let schur = Schur::try_new(matrix, SCHUR_EPSILON, SCHUR_MAX_ITERATIONS).ok_or_else(|| {
        "The first-sweep Jacobian Schur decomposition did not converge.".to_string()
    })?;
    let complex = schur.complex_eigenvalues();
    let eigenvalues = std::array::from_fn(|index| [complex[index].re, complex[index].im]);
    let dominant_index = (0..SIZE)
        .max_by(|left, right| complex[*left].norm().total_cmp(&complex[*right].norm()))
        .unwrap();
    let dominant_eigenvalue = eigenvalues[dominant_index];
    let spectral_radius = complex[dominant_index].norm();
    let (orthogonal, quasi_triangular) = schur.unpack();
    let residual = matrix - orthogonal * quasi_triangular * orthogonal.transpose();
    let scale = matrix.norm();
    let schur_backward_error = if scale == 0.0 {
        residual.norm()
    } else {
        residual.norm() / scale
    };
    if !spectral_radius.is_finite() || !schur_backward_error.is_finite() {
        return Err("The first-sweep Jacobian eigensystem is non-finite.".into());
    }
    Ok((
        eigenvalues,
        dominant_eigenvalue,
        spectral_radius,
        schur_backward_error,
    ))
}

fn multiply(left: Matrix, right: Matrix) -> Matrix {
    std::array::from_fn(|row| {
        std::array::from_fn(|column| {
            (0..SIZE)
                .map(|inner| left[row][inner] * right[inner][column])
                .sum()
        })
    })
}

fn add(left: Matrix, right: Matrix) -> Matrix {
    std::array::from_fn(|row| std::array::from_fn(|column| left[row][column] + right[row][column]))
}

fn add_vector(left: Vector, right: Vector) -> Vector {
    std::array::from_fn(|index| left[index] + right[index])
}

fn shared_atom(left: [usize; 2], right: [usize; 2]) -> Option<usize> {
    left.into_iter().find(|atom| right.contains(atom))
}

fn constraint_distance(
    constraints: &[([usize; 2], f64); SIZE],
    left: usize,
    right: usize,
) -> Option<f64> {
    constraints.iter().find_map(|(atoms, distance)| {
        (unordered_pair(atoms[0], atoms[1]) == unordered_pair(left, right)).then_some(*distance)
    })
}

fn unordered_pair(left: usize, right: usize) -> (usize, usize) {
    if left < right {
        (left, right)
    } else {
        (right, left)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const ISSUE_POSITIONS: Positions = [
        [5.566, 7.728, 3.213],
        [5.494, 7.973, 3.631],
        [5.354, 7.788, 3.773],
        [5.295, 7.811, 4.307],
    ];
    const ISSUE_CONSTRAINTS: [([usize; 2], f64); SIZE] = [
        ([0, 1], 0.4904),
        ([0, 2], 0.6019),
        ([1, 2], 0.2719),
        ([3, 1], 0.7237),
        ([3, 2], 0.5376),
    ];
    const KRAWCZYK_CENTER: Vector = [
        0.171_165_713_36,
        -0.119_055_845_43,
        -0.175_396_850_50,
        0.159_408_328_78,
        -0.197_044_766_24,
    ];

    #[test]
    fn frozen_anchor_root_jacobian_matches_the_exact_certificate_window() {
        let inverse_masses = [0.02; 4];
        let static_matrix = static_coupling(&ISSUE_CONSTRAINTS, &inverse_masses);
        let (preconditioner, zeroed) =
            reference_preconditioner(inverse(static_matrix).unwrap(), &ISSUE_CONSTRAINTS);
        assert_eq!(zeroed, 0);
        let basis = correction_basis(&ISSUE_POSITIONS, &ISSUE_CONSTRAINTS, &inverse_masses);
        let (_, correction_jacobian) = raw_correction_and_jacobian(
            KRAWCZYK_CENTER,
            &ISSUE_POSITIONS,
            &basis,
            &ISSUE_CONSTRAINTS,
            &inverse_masses,
        )
        .unwrap();
        let jacobian = add(identity(), multiply(preconditioner, correction_jacobian));
        let (_, dominant, rho, schur_error) = schur_evidence(jacobian).unwrap();
        let (finite_difference_error, _) = finite_difference_error(
            jacobian,
            KRAWCZYK_CENTER,
            &ISSUE_POSITIONS,
            &basis,
            &ISSUE_CONSTRAINTS,
            &inverse_masses,
            preconditioner,
        )
        .unwrap();

        assert!((dominant[0] + 1.752_269_031_912).abs() < 1e-10);
        assert!(dominant[1].abs() < 1e-12);
        assert!((rho - 1.752_269_031_912).abs() < 1e-10);
        assert!(rho > 1.75 && rho < 1.8);
        assert!(schur_error < 1e-10);
        assert!(finite_difference_error < 1e-6);
    }
}
