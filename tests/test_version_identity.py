from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from constraintguard import __version__
from constraintguard.cli import main
from constraintguard.preflight import _tool_version

ROOT = Path(__file__).resolve().parents[1]


def test_release_surfaces_share_version_0_2_0() -> None:
    versions = {
        __version__,
        _tool_version(),
        tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"],
        tomllib.loads((ROOT / "Cargo.toml").read_text(encoding="utf-8"))["workspace"]["package"][
            "version"
        ],
        tomllib.loads(
            (ROOT / "crates/constraintguard-core/Cargo.toml").read_text(encoding="utf-8")
        )["package"]["version"],
        tomllib.loads(
            (ROOT / "crates/constraintguard-wasm/Cargo.toml").read_text(encoding="utf-8")
        )["package"]["version"],
        json.loads((ROOT / "web/package.json").read_text(encoding="utf-8"))["version"],
    }
    assert versions == {"0.2.0"}


def test_python_cli_reports_release_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    assert capsys.readouterr().out == "constraintguard 0.2.0\n"
