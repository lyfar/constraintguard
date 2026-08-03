use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct ConstraintGraph {
    pub schema_version: String,
    pub source: Source,
    pub atoms: Vec<Atom>,
    pub constraints: Vec<Constraint>,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Source {
    pub name: String,
    pub format: String,
    pub sha256: String,
    pub engine: String,
    pub engine_version: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Atom {
    pub id: u64,
    pub element: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub label: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub position_nm: Option<[f64; 3]>,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Constraint {
    pub id: String,
    pub atom_ids: [u64; 2],
    pub original_value: String,
    pub original_unit: String,
    pub normalized_nm: String,
}
