from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from constraintguard.cli import main
from constraintguard.contracts import CONTRACTS, load_json, validate_document
from constraintguard.jsonio import dumps_json

ROOT = Path(__file__).parents[2]
CHEMIST = ROOT / "fixtures/demo/chemist"

SOURCE_HASHES = {
    "fixtures/LICENSE": "7b165915bd1facd77f79315f082d307c364e89d7903c03b2a7886defda8bada8",
    "fixtures/lammps/two-bond-real.constraint.json": (
        "4dcc2fc526998236b818827d88d86145e27ea312c0aff36281d2079ebb8f45bb"
    ),
    "fixtures/openmm/degenerate-linear.system.xml": (
        "51d251757740a3ebe900c36d0b8253be901a42e7576b2c5927e50b133637fdc9"
    ),
    "fixtures/openmm/degenerate-linear.pdb": (
        "6f3d5f99287eae401b43b2930f5ae0a4cef2b2961041e9a3cc6dbd8ee8cd7032"
    ),
    "fixtures/openmm/impossible-triangle.system.xml": (
        "b58849348b4257c96c703ba5c98ebae59eb35a795fa445a1b25bc2fce8057c09"
    ),
    "fixtures/openmm/impossible-triangle.pdb": (
        "d199feed69115f1d88beee09f172fc059c2fa324c57d7853a21e645a80a8453f"
    ),
    "fixtures/demo/chemist/valid-lammps.graph.json": (
        "f683d053b256a05223d46145c71ca4edb992232891fbb9a7bbf7627886ebcb99"
    ),
    "fixtures/demo/chemist/degenerate-openmm.graph.json": (
        "350ce5ab219946fc75ba982a4088c919b271e83b953b046533c02cc5f759139f"
    ),
    "fixtures/demo/chemist/impossible-openmm.graph.json": (
        "4ee990eb740215f27188d07075a337ea26d0266e6f16a143982d2e9db17872a9"
    ),
}


@pytest.mark.parametrize(
    ("arguments", "artifact"),
    [
        (
            [
                "lammps-fixture",
                "fixtures/lammps/two-bond-real.constraint.json",
            ],
            "valid-lammps.graph.json",
        ),
        (
            [
                "openmm-xml",
                "fixtures/openmm/degenerate-linear.system.xml",
                "--engine-version",
                "8.5.2",
                "--pdb",
                "fixtures/openmm/degenerate-linear.pdb",
            ],
            "degenerate-openmm.graph.json",
        ),
        (
            [
                "openmm-xml",
                "fixtures/openmm/impossible-triangle.system.xml",
                "--engine-version",
                "8.5.2",
                "--pdb",
                "fixtures/openmm/impossible-triangle.pdb",
            ],
            "impossible-openmm.graph.json",
        ),
    ],
)
def test_cli_rebuilds_chemist_graphs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    arguments: list[str],
    artifact: str,
) -> None:
    monkeypatch.chdir(ROOT)
    output = tmp_path / artifact
    arguments.insert(2, str(output))
    assert main(["ingest", *arguments]) == 0
    assert load_json(output) == load_json(CHEMIST / artifact)
    assert output.read_bytes() == dumps_json(load_json(CHEMIST / artifact), newline=True)
    validate_document(CONTRACTS / "constraint-graph.schema.json", output)


def test_source_and_license_hash_manifest_is_pinned() -> None:
    for relative_path, expected in SOURCE_HASHES.items():
        assert sha256((ROOT / relative_path).read_bytes()).hexdigest() == expected


def test_ingest_does_not_re_read_output_for_reference_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(
        "constraintguard.cli.validate_document",
        lambda *_args, **_kwargs: pytest.fail("trusted ingest used reference file validation"),
    )
    output = tmp_path / "graph.json"

    assert (
        main(
            [
                "ingest",
                "openmm-xml",
                "fixtures/openmm/impossible-triangle.system.xml",
                str(output),
                "--engine-version",
                "8.5.2",
                "--pdb",
                "fixtures/openmm/impossible-triangle.pdb",
            ]
        )
        == 0
    )
    assert load_json(output)["schema_version"] == "constraintguard-graph-v0"
