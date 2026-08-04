import json
from hashlib import sha256
from pathlib import Path

import pytest

from constraintguard.adapters.openmm import parse_openmm_system_with_pdb
from constraintguard.adapters.pdb import parse_pdb_atoms

FIXTURES = Path(__file__).parents[2] / "fixtures"


def test_pairs_bounded_pdb_with_openmm_system() -> None:
    system = (FIXTURES / "openmm/degenerate-linear.system.xml").read_bytes()
    pdb = (FIXTURES / "openmm/degenerate-linear.pdb").read_bytes()
    graph = parse_openmm_system_with_pdb(
        system,
        pdb,
        system_name="degenerate-linear.system.xml",
        pdb_name="degenerate-linear.pdb",
        engine_version="8.5.2",
    )

    combined = b"OpenMM System XML\0" + system + b"\0PDB\0" + pdb
    assert graph["source"]["sha256"] == sha256(combined).hexdigest()
    assert graph["source"]["format"] == "openmm-system-xml+pdb"
    assert [atom["element"] for atom in graph["atoms"]] == ["H", "H", "H"]
    assert [atom["label"] for atom in graph["atoms"]] == [
        "A:LIN1:H1",
        "A:LIN1:H2",
        "A:LIN1:H3",
    ]
    assert graph["atoms"][2]["position_nm"] == [2.0, 0.0, 0.0]


def test_pdb_identity_uses_insertion_code_and_omits_blank_components() -> None:
    lines = (FIXTURES / "openmm/impossible-triangle.pdb").read_bytes().splitlines()
    with_insertion_code = bytearray(lines[1])
    with_insertion_code[26] = ord("B")
    serial_only = bytearray(lines[2])
    serial_only[12:16] = b"    "
    serial_only[17:20] = b"   "
    serial_only[21:27] = b"      "

    _, _, labels = parse_pdb_atoms(b"\n".join((with_insertion_code, serial_only)))

    assert labels == ["A:IMP1B:H1", "2"]


def test_streaming_parser_matches_frozen_expected_graph() -> None:
    system = (FIXTURES / "openmm/impossible-triangle.system.xml").read_bytes()
    pdb = (FIXTURES / "openmm/impossible-triangle.pdb").read_bytes()
    expected = json.loads(
        (FIXTURES / "demo/chemist/impossible-openmm.graph.json").read_text(encoding="utf-8")
    )

    actual = parse_openmm_system_with_pdb(
        system,
        pdb,
        system_name="impossible-triangle.system.xml",
        pdb_name="impossible-triangle.pdb",
        engine_version="8.5.2",
    )

    assert actual == expected


def test_rejects_pdb_particle_count_mismatch() -> None:
    system = (FIXTURES / "openmm/degenerate-linear.system.xml").read_bytes()
    pdb = (
        (FIXTURES / "openmm/degenerate-linear.pdb")
        .read_bytes()
        .replace(b"ATOM      3", b"REMARK    ")
    )
    with pytest.raises(ValueError, match="element count"):
        parse_openmm_system_with_pdb(
            system,
            pdb,
            system_name="system.xml",
            pdb_name="short.pdb",
            engine_version="8.5.2",
        )


def test_rejects_pdb_without_a_defensible_particle_mapping() -> None:
    system = (FIXTURES / "openmm/impossible-triangle.system.xml").read_bytes()
    pdb = (
        (FIXTURES / "openmm/impossible-triangle.pdb")
        .read_bytes()
        .replace(b"           H\n", b"           C\n", 1)
    )
    with pytest.raises(ValueError, match="mass-element mapping"):
        parse_openmm_system_with_pdb(
            system,
            pdb,
            system_name="system.xml",
            pdb_name="mismatch.pdb",
            engine_version="8.5.2",
        )


@pytest.mark.parametrize("mass", ["4", "0"])
def test_deliberately_rejects_hmr_and_virtual_site_pdb_pairing(mass: str) -> None:
    system = (
        (FIXTURES / "openmm/impossible-triangle.system.xml")
        .read_bytes()
        .replace(b'mass="1"', f'mass="{mass}"'.encode(), 1)
    )
    pdb = (FIXTURES / "openmm/impossible-triangle.pdb").read_bytes()
    with pytest.raises(ValueError, match="XML-only exact analysis"):
        parse_openmm_system_with_pdb(
            system,
            pdb,
            system_name="system.xml",
            pdb_name="model.pdb",
            engine_version="8.5.2",
        )


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (b"HEADER empty\nEND\n", "no ATOM"),
        (
            b"ATOM      1  H1  LIN A   1       0.000   0.000   0.000\n",
            "element column",
        ),
        (
            b"MODEL        1\nMODEL        2\nEND\n",
            "multiple PDB models",
        ),
        (
            (
                b"MODEL        1\n"
                + (FIXTURES / "openmm/impossible-triangle.pdb").read_bytes()
                + b"ENDMDL\nMODEL        2\n"
                + (FIXTURES / "openmm/impossible-triangle.pdb").read_bytes()
                + b"ENDMDL\n"
            ),
            "multiple PDB models",
        ),
    ],
)
def test_rejects_pdb_outside_bounded_subset(payload: bytes, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_pdb_atoms(payload)
