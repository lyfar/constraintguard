from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from constraintguard import preflight
from constraintguard.cli import main
from constraintguard.contracts import CONTRACTS, load_json, validate_document
from constraintguard.preflight import (
    EXIT_FAILURE,
    EXIT_INPUT,
    EXIT_INTERNAL,
    EXIT_PASS,
    EXIT_WARNING,
    InputError,
    OpenMMJob,
    discover_openmm_directory,
    load_batch_manifest,
    resolve_native_binary,
    run_batch,
)

ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "fixtures"


@pytest.fixture(scope="session")
def native_binary() -> Path:
    subprocess.run(
        ["cargo", "build", "-p", "constraintguard-cli"],
        cwd=ROOT,
        check=True,
    )
    binary = ROOT / "target" / "debug" / "constraintguard-cli"
    assert binary.is_file()
    return binary


@pytest.mark.parametrize(
    ("system", "pdb", "expected_exit", "expected_status", "expected_kind"),
    [
        (
            "corpus/smoke/feasible-triangle.system.xml",
            "corpus/smoke/feasible-triangle.pdb",
            EXIT_PASS,
            "pass",
            None,
        ),
        (
            "openmm/degenerate-linear.system.xml",
            "openmm/degenerate-linear.pdb",
            EXIT_WARNING,
            "warn",
            "degeneracy",
        ),
        (
            "openmm/impossible-triangle.system.xml",
            "openmm/impossible-triangle.pdb",
            EXIT_FAILURE,
            "fail",
            "exact_infeasibility",
        ),
    ],
)
def test_single_raw_openmm_check_uses_native_core_and_stable_exit(
    tmp_path: Path,
    native_binary: Path,
    system: str,
    pdb: str,
    expected_exit: int,
    expected_status: str,
    expected_kind: str | None,
) -> None:
    output = tmp_path / f"{expected_status}.diagnostic.json"
    exit_code = main(
        [
            "check",
            "openmm",
            str(FIXTURES / system),
            "--pdb",
            str(FIXTURES / pdb),
            "--engine-version",
            "8.5.2-test",
            "--output",
            str(output),
            "--native-binary",
            str(native_binary),
        ]
    )

    assert exit_code == expected_exit
    validate_document(CONTRACTS / "diagnostic-result.schema.json", output)
    diagnostic = load_json(output)
    assert diagnostic["summary"]["status"] == expected_status
    assert diagnostic["source"]["engine_version"] == "8.5.2-test"
    assert diagnostic["run_id"].startswith("constraintguard-")
    assert diagnostic["created_at"] != "1970-01-01T00:00:00Z"
    assert diagnostic["summary"]["scan_ms"] >= 0
    assert diagnostic["summary"]["coverage"] == {
        "exact_complete_triangles_examined": 1,
        "openmm_bounded_hinge_components_recognized": 0,
        "openmm_hinge_numerical_screens_evaluated": 0,
        "openmm_hinge_static_warnings": 0,
    }
    kinds = [finding["kind"] for finding in diagnostic["findings"]]
    assert expected_kind is None or expected_kind in kinds


def test_single_raw_input_error_is_machine_readable_and_writes_no_diagnostic(
    tmp_path: Path,
    native_binary: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    malformed = tmp_path / "broken.system.xml"
    malformed.write_text("<System", encoding="utf-8")
    output = tmp_path / "must-not-exist.json"

    exit_code = main(
        [
            "check",
            "openmm",
            str(malformed),
            "--engine-version",
            "8.5.2-test",
            "--output",
            str(output),
            "--native-binary",
            str(native_binary),
        ]
    )

    assert exit_code == EXIT_INPUT
    assert not output.exists()
    error = json.loads(capsys.readouterr().err)
    assert error["schema_version"] == "constraintguard-cli-error-v0"
    assert error["kind"] == "input_error"
    assert "could not be imported" in error["message"]


@pytest.mark.parametrize(
    "alias_kind",
    ("system", "system-hardlink", "pdb-symlink", "unicode-casefold"),
)
def test_single_output_alias_is_rejected_without_touching_inputs(
    tmp_path: Path,
    native_binary: Path,
    capsys: pytest.CaptureFixture[str],
    alias_kind: str,
) -> None:
    system = tmp_path / "Mödel.system.xml"
    pdb = tmp_path / "positions.pdb"
    shutil.copyfile(FIXTURES / "corpus/smoke/feasible-triangle.system.xml", system)
    shutil.copyfile(FIXTURES / "corpus/smoke/feasible-triangle.pdb", pdb)
    system_before = system.read_bytes()
    pdb_before = pdb.read_bytes()

    if alias_kind == "system":
        output = system
    elif alias_kind == "system-hardlink":
        output = tmp_path / "system-hardlink.xml"
        os.link(system, output)
    elif alias_kind == "pdb-symlink":
        output = tmp_path / "pdb-symlink.json"
        output.symlink_to(pdb)
    else:
        output = tmp_path / "MO\u0308DEL.SYSTEM.XML"

    exit_code = main(
        [
            "check",
            "openmm",
            str(system),
            "--pdb",
            str(pdb),
            "--engine-version",
            "8.5.2-test",
            "--output",
            str(output),
            "--native-binary",
            str(native_binary),
        ]
    )

    assert exit_code == EXIT_INPUT
    error = json.loads(capsys.readouterr().err)
    assert error["kind"] == "input_error"
    assert "must not alias" in error["message"]
    assert system.read_bytes() == system_before
    assert pdb.read_bytes() == pdb_before


def test_preflight_preserves_strict_pdb_mapping(
    tmp_path: Path,
    native_binary: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    pdb = tmp_path / "mismatch.pdb"
    pdb.write_bytes(
        (FIXTURES / "openmm/impossible-triangle.pdb")
        .read_bytes()
        .replace(b"           H\n", b"           C\n", 1)
    )
    output = tmp_path / "must-not-exist.json"

    exit_code = main(
        [
            "check",
            "openmm",
            str(FIXTURES / "openmm/impossible-triangle.system.xml"),
            "--pdb",
            str(pdb),
            "--engine-version",
            "8.5.2-test",
            "--output",
            str(output),
            "--native-binary",
            str(native_binary),
        ]
    )

    assert exit_code == EXIT_INPUT
    assert not output.exists()
    error = json.loads(capsys.readouterr().err)
    assert error["kind"] == "input_error"
    assert "mass-element mapping" in error["message"]


def test_manifest_ids_are_unique_after_casefold(tmp_path: Path) -> None:
    manifest = tmp_path / "batch.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "constraintguard-openmm-batch-v0",
                "items": [
                    {
                        "id": "Case",
                        "system": str(FIXTURES / "corpus/smoke/feasible-triangle.system.xml"),
                        "engine_version": "8.5.2-test",
                    },
                    {
                        "id": "case",
                        "system": str(FIXTURES / "corpus/smoke/feasible-triangle.system.xml"),
                        "engine_version": "8.5.2-test",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(InputError, match="case-insensitive duplicate"):
        load_batch_manifest(manifest)


def test_directory_ids_are_unique_after_casefold(tmp_path: Path) -> None:
    inputs = tmp_path / "inputs"
    (inputs / "Case").mkdir(parents=True)
    shutil.copyfile(
        FIXTURES / "corpus/smoke/feasible-triangle.system.xml",
        inputs / "Case" / "model.xml",
    )
    shutil.copyfile(
        FIXTURES / "corpus/smoke/feasible-triangle.system.xml",
        inputs / "case__model.xml",
    )

    with pytest.raises(InputError, match="case-insensitive duplicate"):
        discover_openmm_directory(inputs, "8.5.2-test")


def test_nonempty_batch_output_is_rejected_before_native_resolution(tmp_path: Path) -> None:
    output_dir = tmp_path / "reports"
    output_dir.mkdir()
    sentinel = output_dir / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")
    job = OpenMMJob(
        "case",
        FIXTURES / "corpus/smoke/feasible-triangle.system.xml",
        None,
        "8.5.2-test",
    )

    with pytest.raises(InputError, match="new or empty"):
        run_batch(
            [job],
            output_dir,
            source_mode="manifest",
            source_path=tmp_path / "batch.json",
            native_binary=tmp_path / "must-not-be-resolved",
        )
    assert sentinel.read_text(encoding="utf-8") == "keep"


def test_batch_retry_refuses_stale_output_directory(
    tmp_path: Path,
    native_binary: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output_dir = tmp_path / "reports"
    job = OpenMMJob(
        "case",
        FIXTURES / "corpus/smoke/feasible-triangle.system.xml",
        None,
        "8.5.2-test",
    )
    first_exit, summary_path = run_batch(
        [job],
        output_dir,
        source_mode="directory",
        source_path=FIXTURES / "corpus/smoke",
        native_binary=native_binary,
    )
    summary_before = summary_path.read_bytes()

    retry_exit = main(
        [
            "batch",
            "directory",
            str(FIXTURES / "corpus/smoke"),
            "--engine-version",
            "8.5.2-test",
            "--output-dir",
            str(output_dir),
            "--native-binary",
            str(native_binary),
        ]
    )

    assert first_exit == EXIT_PASS
    assert retry_exit == EXIT_INPUT
    assert summary_path.read_bytes() == summary_before
    error = json.loads(capsys.readouterr().err)
    assert error["kind"] == "input_error"
    assert "new or empty" in error["message"]


def test_directory_batch_output_cannot_live_inside_input_tree(tmp_path: Path) -> None:
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    system = inputs / "model.xml"
    shutil.copyfile(FIXTURES / "corpus/smoke/feasible-triangle.system.xml", system)
    jobs = discover_openmm_directory(inputs, "8.5.2-test")

    with pytest.raises(InputError, match="outside the input directory"):
        run_batch(
            jobs,
            inputs / "reports",
            source_mode="directory",
            source_path=inputs,
            native_binary=tmp_path / "must-not-be-resolved",
        )


def test_default_native_resolution_checks_cargo_even_when_binary_exists(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    binary = tmp_path / "target/release/constraintguard-cli"
    binary.parent.mkdir(parents=True)
    binary.write_text("existing", encoding="utf-8")
    binary.chmod(0o700)
    commands: list[list[str]] = []

    def completed(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.delenv("CONSTRAINTGUARD_NATIVE", raising=False)
    monkeypatch.setattr(preflight, "ROOT", tmp_path)
    monkeypatch.setattr(subprocess, "run", completed)

    assert resolve_native_binary() == binary
    assert commands == [["cargo", "build", "--release", "-p", "constraintguard-cli"]]


@pytest.mark.parametrize("configured_by", ("argument", "environment"))
def test_configured_native_binary_is_caller_owned(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    configured_by: str,
) -> None:
    binary = tmp_path / "constraintguard-cli"
    binary.write_text("caller-owned", encoding="utf-8")
    binary.chmod(0o700)

    def unexpected(*_: object, **__: object) -> subprocess.CompletedProcess[str]:
        raise AssertionError("explicit binary must not invoke cargo")

    monkeypatch.setattr(subprocess, "run", unexpected)
    if configured_by == "environment":
        monkeypatch.setenv("CONSTRAINTGUARD_NATIVE", str(binary))
        explicit = None
    else:
        monkeypatch.delenv("CONSTRAINTGUARD_NATIVE", raising=False)
        explicit = binary

    assert resolve_native_binary(explicit) == binary.resolve()


def test_non_executable_native_is_machine_readable_internal_error(
    tmp_path: Path,
    native_binary: Path,
) -> None:
    binary = tmp_path / "constraintguard-cli"
    shutil.copyfile(native_binary, binary)
    binary.chmod(0o600)
    output = tmp_path / "report.json"

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "constraintguard.cli",
            "check",
            "openmm",
            str(FIXTURES / "corpus/smoke/feasible-triangle.system.xml"),
            "--engine-version",
            "8.5.2-test",
            "--output",
            str(output),
            "--native-binary",
            str(binary),
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == EXIT_INTERNAL
    assert "Traceback" not in completed.stderr
    assert json.loads(completed.stderr)["kind"] == "internal_error"
    assert not output.exists()


def test_unlaunchable_native_is_machine_readable_internal_error(tmp_path: Path) -> None:
    binary = tmp_path / "constraintguard-cli"
    binary.write_text("not an executable format", encoding="utf-8")
    binary.chmod(0o700)
    output = tmp_path / "report.json"

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "constraintguard.cli",
            "check",
            "openmm",
            str(FIXTURES / "corpus/smoke/feasible-triangle.system.xml"),
            "--engine-version",
            "8.5.2-test",
            "--output",
            str(output),
            "--native-binary",
            str(binary),
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == EXIT_INTERNAL
    assert "Traceback" not in completed.stderr
    assert json.loads(completed.stderr)["kind"] == "internal_error"
    assert not output.exists()


def test_missing_cargo_is_machine_readable_internal_error(tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    environment = os.environ.copy()
    environment["PATH"] = str(tmp_path)
    environment.pop("CONSTRAINTGUARD_NATIVE", None)

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "constraintguard.cli",
            "check",
            "openmm",
            str(FIXTURES / "corpus/smoke/feasible-triangle.system.xml"),
            "--engine-version",
            "8.5.2-test",
            "--output",
            str(output),
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=environment,
    )

    assert completed.returncode == EXIT_INTERNAL
    assert "Traceback" not in completed.stderr
    assert json.loads(completed.stderr)["kind"] == "internal_error"
    assert not output.exists()


def test_mixed_manifest_batch_preserves_every_outcome(
    tmp_path: Path,
    native_binary: Path,
) -> None:
    malformed = tmp_path / "broken.system.xml"
    malformed.write_text("<System", encoding="utf-8")
    manifest = tmp_path / "batch.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "constraintguard-openmm-batch-v0",
                "items": [
                    {
                        "id": "pass",
                        "system": str(FIXTURES / "corpus/smoke/feasible-triangle.system.xml"),
                        "pdb": str(FIXTURES / "corpus/smoke/feasible-triangle.pdb"),
                        "engine_version": "8.5.2-test",
                    },
                    {
                        "id": "warn",
                        "system": str(FIXTURES / "openmm/degenerate-linear.system.xml"),
                        "pdb": str(FIXTURES / "openmm/degenerate-linear.pdb"),
                        "engine_version": "8.5.2-test",
                    },
                    {
                        "id": "fail",
                        "system": str(FIXTURES / "openmm/impossible-triangle.system.xml"),
                        "pdb": str(FIXTURES / "openmm/impossible-triangle.pdb"),
                        "engine_version": "8.5.2-test",
                    },
                    {
                        "id": "bad-input",
                        "system": str(malformed),
                        "engine_version": "8.5.2-test",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    output_dir = tmp_path / "reports"

    exit_code = main(
        [
            "batch",
            "manifest",
            str(manifest),
            "--output-dir",
            str(output_dir),
            "--native-binary",
            str(native_binary),
        ]
    )

    assert exit_code == EXIT_INPUT
    summary = load_json(output_dir / "summary.json")
    assert summary["schema_version"] == "constraintguard-batch-summary-v0"
    assert summary["exit_code"] == EXIT_INPUT
    assert summary["counts"] == {
        "total": 4,
        "pass": 1,
        "warn": 1,
        "fail": 1,
        "input_error": 1,
        "internal_error": 0,
    }
    assert summary["coverage"] == {
        "exact_complete_triangles_examined": 3,
        "openmm_bounded_hinge_components_recognized": 0,
        "openmm_hinge_numerical_screens_evaluated": 0,
        "openmm_hinge_static_warnings": 0,
    }
    assert {item["status"] for item in summary["items"]} == {
        "pass",
        "warn",
        "fail",
        "input_error",
    }
    for item in summary["items"]:
        assert (output_dir / item["report"]).is_file()
        if item["status"] == "input_error":
            assert item["coverage"] is None
        else:
            assert item["coverage"]["exact_complete_triangles_examined"] == 1
    assert load_json(output_dir / "items/bad-input.error.json")["kind"] == "input_error"
    assert (
        summary["tool"]["native_binary_sha256"]
        == hashlib.sha256(native_binary.read_bytes()).hexdigest()
    )


def test_directory_batch_discovers_same_stem_pdb_pairs(
    tmp_path: Path,
    native_binary: Path,
) -> None:
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    for name, source in (
        ("valid.system.xml", FIXTURES / "corpus/smoke/feasible-triangle.system.xml"),
        ("valid.pdb", FIXTURES / "corpus/smoke/feasible-triangle.pdb"),
        ("impossible.system.xml", FIXTURES / "openmm/impossible-triangle.system.xml"),
        ("impossible.pdb", FIXTURES / "openmm/impossible-triangle.pdb"),
    ):
        shutil.copyfile(source, inputs / name)
    output_dir = tmp_path / "directory-reports"

    exit_code = main(
        [
            "batch",
            "directory",
            str(inputs),
            "--engine-version",
            "8.5.2-test",
            "--output-dir",
            str(output_dir),
            "--native-binary",
            str(native_binary),
        ]
    )

    assert exit_code == EXIT_FAILURE
    summary = load_json(output_dir / "summary.json")
    assert summary["source"]["mode"] == "directory"
    assert summary["counts"]["total"] == 2
    assert summary["counts"]["pass"] == 1
    assert summary["counts"]["fail"] == 1
    assert all(item["pdb"] is not None for item in summary["items"])
