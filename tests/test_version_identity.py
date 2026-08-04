from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import pytest

from constraintguard import __version__
from constraintguard.cli import main
from constraintguard.preflight import _tool_version

ROOT = Path(__file__).resolve().parents[1]
CURRENT_VERSION = "0.2.3"


def _matched_version(path: Path, pattern: str) -> str:
    match = re.search(pattern, path.read_text(encoding="utf-8"), re.MULTILINE)
    assert match is not None, f"could not read version from {path.relative_to(ROOT)}"
    return match.group(1)


def test_release_surfaces_share_current_version() -> None:
    versions = {
        "Python runtime": __version__,
        "diagnostic tool": _tool_version(),
        "Python project": tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]["version"],
        "Cargo workspace": tomllib.loads((ROOT / "Cargo.toml").read_text(encoding="utf-8"))[
            "workspace"
        ]["package"]["version"],
        "Rust core": tomllib.loads(
            (ROOT / "crates/constraintguard-core/Cargo.toml").read_text(encoding="utf-8")
        )["package"]["version"],
        "Rust WASM": tomllib.loads(
            (ROOT / "crates/constraintguard-wasm/Cargo.toml").read_text(encoding="utf-8")
        )["package"]["version"],
        "web package": json.loads((ROOT / "web/package.json").read_text(encoding="utf-8"))[
            "version"
        ],
        "web export": _matched_version(
            ROOT / "web" / "src" / "lib" / "export.ts",
            r'^export const UI_VERSION = "([^"]+)";$',
        ),
        "citation": _matched_version(ROOT / "CITATION.cff", r"^version:\s*([^\s]+)\s*$"),
    }
    assert versions == dict.fromkeys(versions, CURRENT_VERSION)


def test_python_cli_reports_release_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    assert capsys.readouterr().out == f"constraintguard {CURRENT_VERSION}\n"


def test_current_release_note_names_public_contract_versions() -> None:
    release_note = (ROOT / "docs" / "releases" / f"v{__version__}.md").read_text(encoding="utf-8")
    public_contracts = {
        "constraintguard-graph-v0",
        "constraintguard-diagnostic-v0",
        "constraintguard-openmm-analysis-context-v0",
        "constraintguard-openmm-analysis-input-v0",
        "constraintguard-openmm-batch-v0",
        "constraintguard-batch-summary-v0",
        "constraintguard-item-error-v0",
        "constraintguard-cli-error-v0",
        "constraintguard-repro-v0",
    }

    missing = sorted(contract for contract in public_contracts if contract not in release_note)
    assert missing == []

    required_sections = {
        "## Supported predicates and inputs",
        "## Contract versions",
        "## OCI security gate",
        "## Tested tools and platforms",
        "## Revision-bound evidence",
        "## Known gaps",
        "## Release completion",
    }
    missing_sections = sorted(
        section for section in required_sections if section not in release_note
    )
    assert missing_sections == []
