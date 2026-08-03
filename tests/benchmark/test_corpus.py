import json
from pathlib import Path

from constraintguard.adapters.openmm import parse_openmm_system_with_pdb
from constraintguard.benchmark.manifest import load_manifest
from constraintguard.benchmark.mutations import controlled_triangle_cases
from constraintguard.benchmark.runner import _triangle_count
from constraintguard.contracts import CONTRACTS, validate_trusted_instance

ROOT = Path(__file__).parents[2]
FIXTURES = ROOT / "fixtures"
MANIFEST = FIXTURES / "corpus" / "public-openmm-v0.json"


def test_public_manifest_has_100_independent_pinned_sources() -> None:
    manifest = load_manifest(MANIFEST)

    assert manifest.public_count == 100
    assert len({entry.id for entry in manifest.entries}) == 100
    assert len({entry.source_url for entry in manifest.entries}) == 100
    assert all(entry.kind == "valid_public" for entry in manifest.entries)
    assert all(entry.source_license == "CC0-1.0" for entry in manifest.entries)
    assert manifest.generator["openmm_version"] == "8.5.1"
    assert manifest.generator["pdbfixer_version"] == "1.12.0"
    assert manifest.generator["keep_crystallographic_water"] is True
    assert manifest.generator["preparation_platform"] == "Reference"
    assert (
        manifest.generator["random_seed_policy"]
        == "low 31 bits of the first SHA-256(entry id) word"
    )


def test_manifest_records_selection_failures_without_counting_them() -> None:
    document = json.loads(MANIFEST.read_text())
    failures = document["selection"]["build_failures_before_completion"]

    assert len(failures) == 6
    assert {failure["pdb_id"] for failure in failures}.isdisjoint(
        {entry["id"].removeprefix("rcsb-").upper() for entry in document["entries"]}
    )


def test_controlled_cases_are_separate_and_target_only_complete_triangles() -> None:
    cases = controlled_triangle_cases()

    assert [case["expected_status"] for case in cases] == ["pass", "warn", "fail"]
    assert all(_triangle_count(case["graph"]) == 1 for case in cases)
    assert all(
        case["graph"]["source"]["format"] == "constraintguard-controlled-v0" for case in cases
    )


def test_offline_raw_smoke_graphs_validate_without_openmm_or_network() -> None:
    cases = (
        (
            FIXTURES / "corpus/smoke/feasible-triangle.system.xml",
            FIXTURES / "corpus/smoke/feasible-triangle.pdb",
        ),
        (
            FIXTURES / "openmm/degenerate-linear.system.xml",
            FIXTURES / "openmm/degenerate-linear.pdb",
        ),
        (
            FIXTURES / "openmm/impossible-triangle.system.xml",
            FIXTURES / "openmm/impossible-triangle.pdb",
        ),
    )

    for system_path, pdb_path in cases:
        graph = parse_openmm_system_with_pdb(
            system_path.read_bytes(),
            pdb_path.read_bytes(),
            system_name=system_path.name,
            pdb_name=pdb_path.name,
            engine_version="offline-smoke",
        )
        validate_trusted_instance(CONTRACTS / "constraint-graph.schema.json", graph)
        assert _triangle_count(graph) == 1
