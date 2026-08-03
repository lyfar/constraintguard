use super::{Matrix, SIZE, Vector};

pub(super) fn identity() -> Matrix {
    std::array::from_fn(|row| std::array::from_fn(|column| f64::from(row == column)))
}

pub(super) fn inverse(mut matrix: Matrix) -> Option<Matrix> {
    let mut result = identity();
    for pivot_column in 0..SIZE {
        let pivot_row = (pivot_column..SIZE).max_by(|left, right| {
            matrix[*left][pivot_column]
                .abs()
                .total_cmp(&matrix[*right][pivot_column].abs())
        })?;
        let pivot = matrix[pivot_row][pivot_column];
        if !pivot.is_finite() || pivot.abs() <= f64::EPSILON {
            return None;
        }
        matrix.swap(pivot_column, pivot_row);
        result.swap(pivot_column, pivot_row);
        for column in 0..SIZE {
            matrix[pivot_column][column] /= pivot;
            result[pivot_column][column] /= pivot;
        }
        for row in 0..SIZE {
            if row == pivot_column {
                continue;
            }
            let factor = matrix[row][pivot_column];
            for column in 0..SIZE {
                matrix[row][column] -= factor * matrix[pivot_column][column];
                result[row][column] -= factor * result[pivot_column][column];
            }
        }
    }
    result
        .into_iter()
        .flatten()
        .all(f64::is_finite)
        .then_some(result)
}

pub(super) fn matvec(matrix: Matrix, vector: Vector) -> Vector {
    std::array::from_fn(|row| {
        (0..SIZE)
            .map(|column| matrix[row][column] * vector[column])
            .sum()
    })
}

pub(super) fn sub(left: [f64; 3], right: [f64; 3]) -> [f64; 3] {
    std::array::from_fn(|index| left[index] - right[index])
}

pub(super) fn dot(left: [f64; 3], right: [f64; 3]) -> f64 {
    left.into_iter().zip(right).map(|(a, b)| a * b).sum()
}

pub(super) fn norm(vector: [f64; 3]) -> f64 {
    dot(vector, vector).sqrt()
}
