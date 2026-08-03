"""Parser for ConstraintGuard's bounded LAMMPS constraint fixture."""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation

from ._common import source_record
from .units import (
    canonical_decimal,
    consume_decimal_output,
    normalize_coordinate,
    normalize_length,
)

_TOP_LEVEL = {"format", "engine_version", "unit_style", "atoms", "constraints"}
_ATOM_FIELDS = {"id", "element", "label", "position"}
_CONSTRAINT_FIELDS = {"id", "atom_ids", "value", "unit"}
_UNIT_STYLE_DEFAULT = {"real": "angstrom", "metal": "angstrom", "nano": "nm"}


def _exact_fields(value: dict[str, object], expected: set[str], context: str) -> None:
    unknown = set(value) - expected
    if unknown:
        raise ValueError(f"unsupported {context} field(s): {sorted(unknown)!r}")


def parse_lammps_constraint_fixture(payload: bytes, *, name: str) -> dict[str, object]:
    """Parse lammps-constraint-fixture-v0, not the general LAMMPS grammar."""
    try:
        document = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"invalid LAMMPS constraint fixture JSON: {error}") from error
    if not isinstance(document, dict):
        raise TypeError("LAMMPS constraint fixture must be a JSON object")
    _exact_fields(document, _TOP_LEVEL, "top-level")
    if set(document) != _TOP_LEVEL:
        raise ValueError(f"LAMMPS fixture requires exactly fields {sorted(_TOP_LEVEL)!r}")
    if document["format"] != "lammps-constraint-fixture-v0":
        raise ValueError(f"unsupported LAMMPS fixture format: {document['format']!r}")
    unit_style = document["unit_style"]
    if not isinstance(unit_style, str) or unit_style not in _UNIT_STYLE_DEFAULT:
        raise ValueError(f"unsupported LAMMPS unit style: {unit_style!r}")
    if not isinstance(document["engine_version"], str):
        raise TypeError("LAMMPS engine_version must be a string")
    if not isinstance(document["atoms"], list) or not isinstance(document["constraints"], list):
        raise TypeError("LAMMPS atoms and constraints must be arrays")

    atoms: list[dict[str, object]] = []
    atom_ids: set[int] = set()
    for index, raw_atom in enumerate(document["atoms"]):
        if not isinstance(raw_atom, dict):
            raise TypeError(f"LAMMPS atom {index} must be an object")
        _exact_fields(raw_atom, _ATOM_FIELDS, f"atom {index}")
        if not {"id", "element"} <= set(raw_atom):
            raise ValueError(f"LAMMPS atom {index} requires id and element")
        atom_id = raw_atom["id"]
        if not isinstance(atom_id, int) or isinstance(atom_id, bool) or atom_id < 0:
            raise ValueError(f"LAMMPS atom {index} id must be a non-negative integer")
        if atom_id in atom_ids:
            raise ValueError(f"duplicate LAMMPS atom id: {atom_id}")
        atom_ids.add(atom_id)
        if not isinstance(raw_atom["element"], str) or not raw_atom["element"]:
            raise TypeError(f"LAMMPS atom {index} element must be a non-empty string")
        atom: dict[str, object] = {"id": atom_id, "element": raw_atom["element"]}
        if "label" in raw_atom:
            if not isinstance(raw_atom["label"], str):
                raise TypeError(f"LAMMPS atom {index} label must be a string")
            atom["label"] = raw_atom["label"]
        if "position" in raw_atom:
            position = raw_atom["position"]
            if not isinstance(position, list) or len(position) != 3:
                raise ValueError(f"LAMMPS atom {index} position requires three values")
            unit = _UNIT_STYLE_DEFAULT[unit_style]
            atom["position_nm"] = [normalize_coordinate(value, unit) for value in position]
        atoms.append(atom)

    constraints: list[dict[str, object]] = []
    constraint_ids: set[str] = set()
    decimal_output = 0
    for index, raw_constraint in enumerate(document["constraints"]):
        if not isinstance(raw_constraint, dict):
            raise TypeError(f"LAMMPS constraint {index} must be an object")
        _exact_fields(raw_constraint, _CONSTRAINT_FIELDS, f"constraint {index}")
        if not {"id", "atom_ids", "value"} <= set(raw_constraint):
            raise ValueError(f"LAMMPS constraint {index} requires id, atom_ids and value")
        constraint_id = raw_constraint["id"]
        if not isinstance(constraint_id, str) or not constraint_id:
            raise ValueError(f"LAMMPS constraint {index} id must be a non-empty string")
        if constraint_id in constraint_ids:
            raise ValueError(f"duplicate LAMMPS constraint id: {constraint_id!r}")
        constraint_ids.add(constraint_id)
        edge = raw_constraint["atom_ids"]
        if (
            not isinstance(edge, list)
            or len(edge) != 2
            or any(not isinstance(atom_id, int) or atom_id not in atom_ids for atom_id in edge)
        ):
            raise ValueError(f"LAMMPS constraint {index} references unknown atom ids")
        if edge[0] == edge[1]:
            raise ValueError(f"LAMMPS constraint {index} cannot be a self-constraint")
        value = raw_constraint["value"]
        unit = raw_constraint.get("unit", _UNIT_STYLE_DEFAULT[unit_style])
        if not isinstance(value, str) or not isinstance(unit, str):
            raise TypeError(f"LAMMPS constraint {index} value and unit must be strings")
        try:
            original = canonical_decimal(Decimal(value))
        except InvalidOperation as error:
            raise ValueError(f"LAMMPS constraint {index} has an invalid decimal value") from error
        normalized = normalize_length(original, unit)
        decimal_output = consume_decimal_output(decimal_output, original, normalized)
        constraints.append(
            {
                "id": constraint_id,
                "atom_ids": edge,
                "original_value": original,
                "original_unit": unit,
                "normalized_nm": normalized,
            }
        )

    return {
        "schema_version": "constraintguard-graph-v0",
        "source": source_record(
            payload,
            name=name,
            format_name="lammps-constraint-fixture-v0",
            engine="LAMMPS",
            engine_version=document["engine_version"],
        ),
        "atoms": atoms,
        "constraints": constraints,
    }
