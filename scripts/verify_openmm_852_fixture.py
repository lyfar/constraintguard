#!/usr/bin/env python3
"""Deserialize and replay the public issue-3603 fixture in pinned OpenMM 8.5.2."""

from __future__ import annotations

import json
import sys
from pathlib import Path

EXPECTED_CONSTRAINTS = (
    (0, 1, 0.4904),
    (0, 2, 0.6019),
    (1, 2, 0.2719),
    (3, 1, 0.7237),
    (3, 2, 0.5376),
)
PINNED_VERSION = "8.5.2"


def main() -> int:
    try:
        import openmm
        from openmm import app, unit
    except ImportError:
        print("ERROR: OpenMM 8.5.2 is not installed", file=sys.stderr)
        return 2

    actual_version = openmm.Platform.getOpenMMVersion()
    if actual_version != PINNED_VERSION:
        print(
            f"ERROR: verifier requires OpenMM {PINNED_VERSION}, found {actual_version}",
            file=sys.stderr,
        )
        return 2

    root = Path(__file__).resolve().parents[1]
    system_path = root / "fixtures/openmm/issue-3603.system.xml"
    pdb_path = root / "fixtures/openmm/issue-3603.pdb"
    system = openmm.XmlSerializer.deserialize(system_path.read_text())
    assert system.getNumParticles() == 4
    assert system.getNumConstraints() == 5
    masses = [
        system.getParticleMass(index).value_in_unit(unit.dalton)
        for index in range(system.getNumParticles())
    ]
    assert masses == [50.0] * 4
    constraints = [
        (
            *system.getConstraintParameters(index)[:2],
            system.getConstraintParameters(index)[2].value_in_unit(unit.nanometer),
        )
        for index in range(system.getNumConstraints())
    ]
    for actual, expected in zip(constraints, EXPECTED_CONSTRAINTS, strict=True):
        assert actual[:2] == expected[:2]
        assert abs(actual[2] - expected[2]) < 1e-15

    pdb = app.PDBFile(str(pdb_path))
    platform = openmm.Platform.getPlatformByName("Reference")

    def replay(tolerance: float) -> float:
        integrator = openmm.VerletIntegrator(0.001)
        context = openmm.Context(system, integrator, platform)
        context.setPositions(pdb.positions)
        context.applyConstraints(tolerance)
        coordinates = (
            context.getState(getPositions=True).getPositions().value_in_unit(unit.nanometer)
        )
        maximum = max(abs(value) for position in coordinates for value in position)
        del context
        del integrator
        return maximum

    loose_maximum = replay(0.01)
    issue_maximum = replay(0.001)
    assert loose_maximum < 10.0
    assert issue_maximum > 1e20
    print(
        json.dumps(
            {
                "openmm_version": actual_version,
                "platform": "Reference",
                "particles": system.getNumParticles(),
                "constraints": system.getNumConstraints(),
                "loose_tolerance_max_abs_nm": loose_maximum,
                "issue_tolerance_max_abs_nm": issue_maximum,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
