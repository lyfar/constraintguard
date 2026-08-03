import hashlib
import json
from pathlib import Path

import pytest

from constraintguard.adapters.lammps import parse_lammps_constraint_fixture

FIXTURE = Path(__file__).parents[2] / "fixtures/lammps/two-bond-real.constraint.json"


def test_parses_bounded_fixture_without_lammps_or_gpu():
    payload = FIXTURE.read_bytes()
    graph = parse_lammps_constraint_fixture(payload, name=FIXTURE.name)

    assert graph["schema_version"] == "constraintguard-graph-v0"
    assert graph["source"] == {
        "name": FIXTURE.name,
        "format": "lammps-constraint-fixture-v0",
        "sha256": hashlib.sha256(payload).hexdigest(),
        "engine": "LAMMPS",
        "engine_version": "4 Jul 2026 - Development - d3b14f6",
    }
    assert graph["atoms"][1]["position_nm"] == [-0.1, 0.0, 0.0]
    assert [constraint["normalized_nm"] for constraint in graph["constraints"]] == [
        "0.1",
        "0.1",
    ]


def test_explicit_unit_overrides_style_default_exactly():
    document = json.loads(FIXTURE.read_bytes())
    document["constraints"][0]["value"] = "250"
    document["constraints"][0]["unit"] = "pm"
    graph = parse_lammps_constraint_fixture(
        json.dumps(document).encode(), name="explicit-unit.json"
    )
    assert graph["constraints"][0]["original_value"] == "250"
    assert graph["constraints"][0]["original_unit"] == "pm"
    assert graph["constraints"][0]["normalized_nm"] == "0.25"


@pytest.mark.parametrize(
    "mutation, message",
    [
        (
            lambda value: value.update({"command": "run 1"}),
            "unsupported top-level field",
        ),
        (
            lambda value: value.update({"unit_style": "lj"}),
            "unsupported LAMMPS unit style",
        ),
        (
            lambda value: value["constraints"][0].update({"atom_ids": [0, 99]}),
            "unknown atom ids",
        ),
        (
            lambda value: value["constraints"][0].update({"kind": "angle"}),
            "unsupported constraint 0 field",
        ),
    ],
)
def test_rejects_grammar_outside_bounded_fixture(mutation, message):
    document = json.loads(FIXTURE.read_bytes())
    mutation(document)
    with pytest.raises(ValueError, match=message):
        parse_lammps_constraint_fixture(json.dumps(document).encode(), name="bad.json")


@pytest.mark.parametrize("coordinate", ["0", "-0", ".5", "-.5", "1e2", "-1.25E-2"])
def test_accepts_bounded_coordinate_grammar(coordinate):
    document = json.loads(FIXTURE.read_bytes())
    document["atoms"][0]["position"][0] = coordinate
    graph = parse_lammps_constraint_fixture(json.dumps(document).encode(), name="coordinate.json")
    assert graph["atoms"][0]["position_nm"][0] == pytest.approx(float(coordinate) * 0.1)


@pytest.mark.parametrize(
    "coordinate",
    ["01", "-01", "+0", "+1", "1.", "NaN", "1e10000", "1e-10001"],
)
def test_rejects_coordinates_outside_bounded_grammar(coordinate):
    document = json.loads(FIXTURE.read_bytes())
    document["atoms"][0]["position"][0] = coordinate
    with pytest.raises(ValueError):
        parse_lammps_constraint_fixture(json.dumps(document).encode(), name="coordinate.json")


@pytest.mark.parametrize(
    ("coordinate", "expected"),
    [
        ("2.4e-323", 0.0),
        ("1e-10000", 0.0),
        ("1.7976931348623157e309", float.fromhex("0x1.fffffffffffffp+1023")),
        ("1.23456789012345678901234567895", 0.12345678901234568),
    ],
)
def test_scales_coordinates_exactly_before_the_float_boundary(coordinate, expected):
    document = json.loads(FIXTURE.read_bytes())
    document["atoms"][0]["position"][0] = coordinate
    graph = parse_lammps_constraint_fixture(json.dumps(document).encode(), name="coordinate.json")
    assert graph["atoms"][0]["position_nm"][0] == expected
