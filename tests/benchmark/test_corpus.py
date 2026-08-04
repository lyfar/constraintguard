import json
import subprocess
from pathlib import Path

from constraintguard.adapters.openmm import parse_openmm_system_with_pdb
from constraintguard.benchmark.manifest import file_sha256, load_manifest
from constraintguard.benchmark.mutations import controlled_triangle_cases
from constraintguard.benchmark.runner import _evidence_environment, _triangle_count
from constraintguard.contracts import CONTRACTS, validate_trusted_instance

ROOT = Path(__file__).parents[2]
FIXTURES = ROOT / "fixtures"
MANIFEST = FIXTURES / "corpus" / "public-openmm-v0.json"
INCIDENTS = FIXTURES / "corpus" / "incidents-v0.json"
PR5368_RECEIPT = ROOT / "docs/qa/receipts/2026-08-04-openmm-pr5368/context-benchmark.json"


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


def test_evidence_environment_binds_receipt_to_source_and_binary(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    subprocess.run(["git", "init", "--quiet"], cwd=repository, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"], cwd=repository, check=True
    )
    subprocess.run(
        ["git", "config", "user.name", "ConstraintGuard test"], cwd=repository, check=True
    )
    tracked = repository / "tracked.txt"
    tracked.write_text("clean\n")
    subprocess.run(["git", "add", "tracked.txt"], cwd=repository, check=True)
    subprocess.run(["git", "commit", "--quiet", "-m", "fixture"], cwd=repository, check=True)

    binary = tmp_path / "analyzer"
    binary.write_bytes(b"native-test-binary")

    clean_environment = _evidence_environment(repository, binary)
    tracked.write_text("dirty\n")
    dirty_environment = _evidence_environment(repository, binary)

    assert len(clean_environment["repository_revision"]) == 40
    assert clean_environment["repository_dirty"] is False
    assert dirty_environment["repository_dirty"] is True
    assert clean_environment["native_analyzer_sha256"] == (
        "0d1acd0569523708ec00734efe46b0ca103bb1bebe4ecb964e0fe4118aefeb90"
    )


def test_incident_corpus_fixture_hashes_and_claim_classes_are_pinned() -> None:
    document = json.loads(INCIDENTS.read_text())

    assert document["schema_version"] == "constraintguard-incident-corpus-v0"
    assert [case["classification"] for case in document["cases"]] == [
        "public_incident_reconstruction",
        "authored_exact_oracle_control",
        "authored_exact_oracle_control",
        "authored_exact_oracle_control",
    ]
    for case in document["cases"]:
        for fixture in case["fixtures"]:
            assert file_sha256(ROOT / fixture["path"]) == fixture["sha256"]


def test_openmm_pr5368_receipt_is_revision_and_probe_bound() -> None:
    receipt = json.loads(PR5368_RECEIPT.read_text())

    assert receipt["base_revision"] == "e91a4d9e5a21bcefdbd9468df7a6d296788108b5"
    assert receipt["head_revision"] == "ed57db2fb7d88615f2d57288872214909b7aae97"
    assert receipt["rounds_per_variant"] == 30
    assert len(receipt["results"]) == 17
    assert receipt["artifacts"]["probe_source_sha256"] == file_sha256(
        ROOT / "benchmarks/openmm-pr5368/context_creation.cpp"
    )
    assert all(len(result["base_samples_ms"]) == 30 for result in receipt["results"])
    assert all(len(result["head_samples_ms"]) == 30 for result in receipt["results"])
