//! Exact checks for complete constrained triangles.
//!
//! The mathematical boundary follows Lean Pool #271 declarations
//! `DistanceGeometry.schoenberg`, `cayleyMenger_det_triangle`, and
//! `cayleyMenger_det_triangle_centeredGram`. Those exact-real results justify
//! the complete-triangle Gram predicate; they do not provide an arbitrary
//! sparse/noisy distance-completion solver or a floating-point tolerance.

mod decimal;
mod diagnostic;
mod graph;
mod openmm;
mod triangle;

pub use decimal::{DecimalError, ExactDecimal};
pub use diagnostic::{
    AnalysisOptions, DiagnosticError, DiagnosticResult, analyze_graph,
    analyze_graph_with_openmm_context, analyze_json, analyze_openmm_json,
};
pub use graph::{Atom, Constraint, ConstraintGraph, Source};
pub use openmm::{
    OpenMmAnalysisContext, OpenMmAnalysisInput, OpenMmHarmonicAngle, OpenMmInputHashes,
    OpenMmParticle, OpenMmPosition, OpenMmProfile,
};
pub use triangle::{TriangleCertificate, TriangleClass, classify_triangle};
