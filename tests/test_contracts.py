from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from constraintguard import cli
from constraintguard.adapters.openmm import parse_openmm_analysis_input
from constraintguard.cli import main
from constraintguard.contract_validation import (
    ContractValidationError,
    assert_supported_schema,
)
from constraintguard.contracts import (
    CONTRACT_FIXTURES,
    CONTRACTS,
    load_json,
    validate_demo_fixtures,
    validate_trusted_instance,
)

ROOT = Path(__file__).parents[1]
JSON_FIXTURES = tuple(sorted((ROOT / "fixtures").rglob("*.json")))
OPENMM_BATCH_SCHEMA = CONTRACTS / "openmm-batch.schema.json"
OPENMM_CONTEXT_SCHEMA = CONTRACTS / "openmm-analysis-context.schema.json"
OPENMM_INPUT_SCHEMA = CONTRACTS / "openmm-analysis-input.schema.json"
SHIPPED_CONTRACT_FIXTURES = (
    *(
        (CONTRACTS / "constraint-graph.schema.json", path)
        for path in sorted((ROOT / "fixtures").rglob("*.graph.json"))
    ),
    (
        CONTRACTS / "diagnostic-result.schema.json",
        ROOT / "fixtures/demo/impossible-triangle.result.json",
    ),
    (OPENMM_BATCH_SCHEMA, ROOT / "examples/openmm-demo-batch.json"),
)


def _reference_registry() -> Registry:
    resources = []
    for schema_path in CONTRACTS.glob("*.json"):
        schema = load_json(schema_path)
        if isinstance(schema, dict) and isinstance(schema.get("$id"), str):
            resources.append((schema["$id"], Resource.from_contents(schema)))
    return Registry().with_resources(resources)


def _reference_accepts(schema_path: Path, document: Any) -> bool:
    schema = load_json(schema_path)
    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
        registry=_reference_registry(),
    )
    return validator.is_valid(document)


def _trusted_accepts(schema_path: Path, document: Any) -> bool:
    try:
        validate_trusted_instance(schema_path, document)
    except ContractValidationError:
        return False
    return True


def _adversarial_documents() -> tuple[tuple[Path, dict[str, object]], ...]:
    graph_path, graph_fixture = CONTRACT_FIXTURES[0]
    result_path, result_fixture = CONTRACT_FIXTURES[1]
    graph = load_json(graph_fixture)
    result = load_json(result_fixture)
    manifest = load_json(ROOT / "examples/openmm-demo-batch.json")
    analysis_input = parse_openmm_analysis_input(
        (ROOT / "fixtures/openmm/issue-3603.system.xml").read_bytes(),
        (ROOT / "fixtures/openmm/issue-3603.pdb").read_bytes(),
        system_name="issue-3603.system.xml",
        pdb_name="issue-3603.pdb",
        openmm_version="8.5.2",
        platform="Reference",
        tolerance="0.001",
        particle_order_confirmed=True,
    )
    analysis_context = analysis_input["analysis_context"]
    documents: list[tuple[Path, dict[str, object]]] = []

    def add_graph(mutator: Any) -> None:
        document = deepcopy(graph)
        mutator(document)
        documents.append((graph_path, document))

    def add_result(mutator: Any) -> None:
        document = deepcopy(result)
        mutator(document)
        documents.append((result_path, document))

    def add_manifest(mutator: Any) -> None:
        document = deepcopy(manifest)
        mutator(document)
        documents.append((OPENMM_BATCH_SCHEMA, document))

    def add_context(mutator: Any) -> None:
        document = deepcopy(analysis_context)
        mutator(document)
        documents.append((OPENMM_CONTEXT_SCHEMA, document))

    def add_analysis_input(mutator: Any) -> None:
        document = deepcopy(analysis_input)
        mutator(document)
        documents.append((OPENMM_INPUT_SCHEMA, document))

    # Required properties and exact object surfaces.
    add_graph(lambda value: value.pop("source"))
    add_graph(lambda value: value.update(extra=True))
    add_result(lambda value: value.pop("provenance"))
    add_result(lambda value: value.update(extra=True))
    add_manifest(lambda value: value.pop("items"))
    add_manifest(lambda value: value.update(extra=True))
    add_context(lambda value: value.pop("profile"))
    add_context(lambda value: value.update(extra=True))
    add_analysis_input(lambda value: value.pop("graph"))
    add_analysis_input(lambda value: value.update(extra=True))

    # Wrong primitive types, constants, and enums.
    add_graph(lambda value: value.update(atoms="not-an-array"))
    add_graph(lambda value: value.update(schema_version="wrong"))
    add_result(lambda value: value["summary"].update(status=7))
    add_result(lambda value: value["summary"].update(status="unknown"))
    add_manifest(lambda value: value.update(schema_version="wrong"))
    add_manifest(lambda value: value.update(items={}))
    add_context(lambda value: value.update(uses_periodic_boundary_conditions="false"))
    add_analysis_input(lambda value: value.update(schema_version="wrong"))

    # Pattern/decimal, array-bound, and numeric-bound failures.
    add_graph(lambda value: value["source"].update(sha256="not-a-hash"))
    add_graph(lambda value: value["atoms"][0].update(id=-1))
    add_graph(lambda value: value["atoms"][0].update(position_nm=[0.0, 0.0]))
    add_graph(lambda value: value["constraints"][0].update(atom_ids=[0]))
    add_graph(lambda value: value["constraints"][0].update(original_value="1."))
    add_graph(lambda value: value["constraints"][0].update(normalized_nm="01"))
    add_result(lambda value: value.update(run_id=""))
    add_result(lambda value: value.update(created_at="not-a-date"))
    add_result(lambda value: value["summary"].update(finding_count=-1))
    add_result(lambda value: value["summary"].pop("coverage"))
    add_result(
        lambda value: value["summary"]["coverage"].update(exact_complete_triangles_examined=-1)
    )
    add_result(lambda value: value["summary"].update(scan_ms=-0.1))
    add_result(lambda value: value["model"]["atoms"][0].update(position=[0.0, 0.0]))
    add_result(lambda value: value["findings"][0]["remediation"].update(automatic=True))
    add_manifest(lambda value: value.update(items=[]))
    add_manifest(lambda value: value["items"][0].update(id="bad id"))
    add_manifest(lambda value: value["items"][0].update(system=""))
    add_context(lambda value: value["profile"].update(tolerance=f"0.{('1' * 129)}"))
    add_context(lambda value: value["positions"][0].update(position_nm=[0.0, 0.0]))
    add_analysis_input(lambda value: value["graph"]["source"].update(sha256="bad"))
    return tuple(documents)


def test_schemas_and_demo_fixtures_validate() -> None:
    assert len(validate_demo_fixtures()) == 4


@pytest.mark.parametrize(("schema_path", "fixture_path"), CONTRACT_FIXTURES)
def test_fixture_declares_schema_version(schema_path: Path, fixture_path: Path) -> None:
    schema = load_json(schema_path)
    fixture = load_json(fixture_path)
    assert fixture["schema_version"] == schema["properties"]["schema_version"]["const"]


@pytest.mark.parametrize(("schema_path", "fixture_path"), SHIPPED_CONTRACT_FIXTURES)
def test_bundled_validator_matches_reference_on_every_shipped_contract_fixture(
    schema_path: Path, fixture_path: Path
) -> None:
    document = load_json(fixture_path)
    assert _reference_accepts(schema_path, document)
    assert _trusted_accepts(schema_path, document)


def test_bundled_validator_matches_reference_on_openmm_analysis_contracts() -> None:
    document = parse_openmm_analysis_input(
        (ROOT / "fixtures/openmm/issue-3603.system.xml").read_bytes(),
        (ROOT / "fixtures/openmm/issue-3603.pdb").read_bytes(),
        system_name="issue-3603.system.xml",
        pdb_name="issue-3603.pdb",
        openmm_version="8.5.2",
        platform="Reference",
        tolerance="0.001",
        particle_order_confirmed=True,
    )
    for schema_path, payload in (
        (OPENMM_CONTEXT_SCHEMA, document["analysis_context"]),
        (OPENMM_INPUT_SCHEMA, document),
    ):
        assert _reference_accepts(schema_path, payload)
        assert _trusted_accepts(schema_path, payload)


@pytest.mark.parametrize("schema_path", tuple(path for path, _fixture in CONTRACT_FIXTURES))
@pytest.mark.parametrize("fixture_path", JSON_FIXTURES)
def test_trusted_validator_matches_reference_on_all_json_fixtures(
    schema_path: Path, fixture_path: Path
) -> None:
    document = load_json(fixture_path)
    assert _trusted_accepts(schema_path, document) == _reference_accepts(schema_path, document)


@pytest.mark.parametrize(("schema_path", "document"), _adversarial_documents())
def test_trusted_validator_matches_reference_on_adversarial_documents(
    schema_path: Path, document: dict[str, object]
) -> None:
    assert not _reference_accepts(schema_path, document)
    assert not _trusted_accepts(schema_path, document)


def test_invalid_result_is_rejected(tmp_path: Path) -> None:
    _, result_path = CONTRACT_FIXTURES[1]
    result = load_json(result_path)
    result["summary"]["status"] = "unknown"
    invalid_path = tmp_path / "invalid-result.json"
    invalid_path.write_text(json.dumps(result), encoding="utf-8")

    with pytest.raises(ContractValidationError):
        main(["validate", "result", str(invalid_path)])


def test_validate_command_uses_bundled_validator(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[Path, Path]] = []
    reference = cli.validate_document

    def recording_validate(schema_path: Path, document_path: Path) -> None:
        calls.append((schema_path, document_path))
        reference(schema_path, document_path)

    monkeypatch.setattr(cli, "validate_document", recording_validate)
    document = ROOT / "fixtures/demo/impossible-triangle.graph.json"

    assert main(["validate", "graph", str(document)]) == 0
    assert calls == [(CONTRACTS / "constraint-graph.schema.json", document)]
    assert capsys.readouterr().out.strip() == str(document)


def test_bundled_validator_fails_closed_on_unsupported_schema_keyword(tmp_path: Path) -> None:
    schema = tmp_path / "unsupported.schema.json"
    schema.write_text(
        json.dumps({"type": "object", "allOf": [{"type": "object"}]}),
        encoding="utf-8",
    )

    with pytest.raises(ContractValidationError, match="unsupported schema keywords: allOf"):
        validate_trusted_instance(schema, {})


def test_bundled_validator_fails_closed_on_unknown_and_cyclic_refs() -> None:
    with pytest.raises(ContractValidationError, match="unknown \\$ref"):
        assert_supported_schema({"$ref": "urn:missing"}, registry={})

    cyclic = {"$ref": "urn:cycle"}
    with pytest.raises(ContractValidationError, match="cyclic \\$ref"):
        assert_supported_schema(cyclic, registry={"urn:cycle": cyclic})


def test_cli_prints_demo(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["print-demo"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["schema_version"] == "constraintguard-diagnostic-v0"
