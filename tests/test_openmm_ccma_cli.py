import subprocess
from pathlib import Path

import pytest

from constraintguard.cli import main
from constraintguard.contracts import load_json
from constraintguard.preflight import EXIT_PASS, EXIT_WARNING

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
    ("tolerance", "expected_exit", "expected_result"),
    [
        ("0.001", EXIT_WARNING, "risk-signal"),
        ("0.01", EXIT_PASS, None),
    ],
)
def test_issue_3603_raw_xml_pdb_reaches_contextual_native_screen(
    tmp_path: Path,
    native_binary: Path,
    tolerance: str,
    expected_exit: int,
    expected_result: str | None,
) -> None:
    output = tmp_path / f"issue-3603-{tolerance}.diagnostic.json"
    exit_code = main(
        [
            "check",
            "openmm",
            str(FIXTURES / "openmm/issue-3603.system.xml"),
            "--pdb",
            str(FIXTURES / "openmm/issue-3603.pdb"),
            "--engine-version",
            "8.5.2",
            "--platform",
            "Reference",
            "--tolerance",
            tolerance,
            "--confirm-particle-order",
            "--output",
            str(output),
            "--native-binary",
            str(native_binary),
        ]
    )

    assert exit_code == expected_exit
    diagnostic = load_json(output)
    assert diagnostic["summary"]["coverage"] == {
        "exact_complete_triangles_examined": 2,
        "openmm_bounded_hinge_components_recognized": 1,
        "openmm_hinge_numerical_screens_evaluated": 1,
        "openmm_hinge_static_warnings": 0,
    }
    if expected_result is None:
        assert diagnostic["summary"]["status"] == "pass"
        assert diagnostic["findings"] == []
        return
    finding = next(
        finding
        for finding in diagnostic["findings"]
        if finding["id"] == "openmm-ccma-hinge-0-1-2-3"
    )
    assert finding["evidence"]["result"] == expected_result
    assert finding["evidence"]["spectral_radius"] == pytest.approx(1.7572297864692734, abs=1e-10)
    assert finding["evidence"]["schur_backward_error"] < 1e-10
    assert finding["evidence"]["finite_difference_max_abs_error"] < 1e-6


@pytest.mark.parametrize("platform", ["CPU", "Common", "GPU", "CUDA", "OpenCL", "HIP"])
def test_public_cli_returns_input_error_for_unsupported_platform(
    tmp_path: Path,
    native_binary: Path,
    platform: str,
) -> None:
    output = tmp_path / f"unsupported-{platform}.json"
    completed = subprocess.run(
        [
            "uv",
            "run",
            "--frozen",
            "constraintguard",
            "check",
            "openmm",
            str(FIXTURES / "openmm/issue-3603.system.xml"),
            "--pdb",
            str(FIXTURES / "openmm/issue-3603.pdb"),
            "--engine-version",
            "8.5.2",
            "--platform",
            platform,
            "--tolerance",
            "0.001",
            "--confirm-particle-order",
            "--output",
            str(output),
            "--native-binary",
            str(native_binary),
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 30
    assert '"kind":"input_error"' in completed.stderr
    assert "only the Reference platform" in completed.stderr
    assert not output.exists()
