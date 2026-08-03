"""Deterministic exact-triangle cases kept outside the public denominator."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from typing import Any


def _base_triangle() -> dict[str, Any]:
    payload = b"ConstraintGuard controlled exact triangle v0"
    return {
        "schema_version": "constraintguard-graph-v0",
        "source": {
            "name": "controlled-feasible-triangle",
            "format": "constraintguard-controlled-v0",
            "sha256": sha256(payload).hexdigest(),
            "engine": "ConstraintGuard",
            "engine_version": "controlled-v0",
        },
        "atoms": [
            {"id": 0, "element": "C", "position_nm": [0.0, 0.0, 0.0]},
            {"id": 1, "element": "C", "position_nm": [1.0, 0.0, 0.0]},
            {"id": 2, "element": "C", "position_nm": [0.5, 0.8660254037844386, 0.0]},
        ],
        "constraints": [
            {
                "id": "controlled-0-1",
                "atom_ids": [0, 1],
                "original_value": "1",
                "original_unit": "nm",
                "normalized_nm": "1",
            },
            {
                "id": "controlled-0-2",
                "atom_ids": [0, 2],
                "original_value": "1",
                "original_unit": "nm",
                "normalized_nm": "1",
            },
            {
                "id": "controlled-1-2",
                "atom_ids": [1, 2],
                "original_value": "1",
                "original_unit": "nm",
                "normalized_nm": "1",
            },
        ],
    }


def _set_last_distance(graph: dict[str, Any], value: str, name: str) -> dict[str, Any]:
    case = deepcopy(graph)
    case["source"]["name"] = name
    case["constraints"][-1]["original_value"] = value
    case["constraints"][-1]["normalized_nm"] = value
    return case


def controlled_triangle_cases() -> tuple[dict[str, Any], ...]:
    """Return pass, boundary-warning and exact-failure cases with explicit oracles."""
    feasible = _base_triangle()
    degenerate = _set_last_distance(feasible, "2", "controlled-degenerate-triangle")
    impossible = _set_last_distance(feasible, "3", "controlled-impossible-triangle")
    return (
        {
            "id": "controlled-feasible",
            "expected_status": "pass",
            "expected_kind": None,
            "graph": feasible,
        },
        {
            "id": "controlled-degenerate",
            "expected_status": "warn",
            "expected_kind": "degeneracy",
            "graph": degenerate,
        },
        {
            "id": "controlled-impossible",
            "expected_status": "fail",
            "expected_kind": "exact_infeasibility",
            "graph": impossible,
        },
    )
