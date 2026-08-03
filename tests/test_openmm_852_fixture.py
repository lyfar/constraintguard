import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_issue_fixture_deserializes_and_replays_in_pinned_openmm() -> None:
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts/verify_openmm_852_fixture.py")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert '"openmm_version": "8.5.2"' in completed.stdout
    assert '"platform": "Reference"' in completed.stdout
