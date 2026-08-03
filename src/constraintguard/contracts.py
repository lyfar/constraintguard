"""Validation for the frozen ConstraintGuard v0 JSON contracts."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from constraintguard.contract_validation import (
    ContractValidationError,
    assert_supported_schema,
    validate_instance,
)

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts"
DEMO_FIXTURES = ROOT / "fixtures" / "demo"

CONTRACT_FIXTURES = (
    (
        CONTRACTS / "constraint-graph.schema.json",
        DEMO_FIXTURES / "impossible-triangle.graph.json",
    ),
    (
        CONTRACTS / "diagnostic-result.schema.json",
        DEMO_FIXTURES / "impossible-triangle.result.json",
    ),
)


def load_json(path: Path) -> Any:
    """Load a UTF-8 JSON document."""
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def validate_document(schema_path: Path, document_path: Path) -> None:
    """Validate one document against the frozen supported Draft 2020-12 subset."""
    validate_trusted_instance(schema_path, load_json(document_path))


@cache
def _schema_registry() -> dict[str, dict[str, Any]]:
    """Load local contract IDs for the two frozen cross-schema references."""
    registry: dict[str, dict[str, Any]] = {}
    for contract_path in CONTRACTS.glob("*.json"):
        contract = load_json(contract_path)
        if isinstance(contract, dict) and isinstance(contract.get("$id"), str):
            registry[contract["$id"]] = contract
    return registry


@cache
def _trusted_schema(schema_path: Path) -> dict[str, Any]:
    """Load one frozen schema and fail closed when its keyword subset changes."""
    schema = load_json(schema_path)
    if not isinstance(schema, dict):
        raise ContractValidationError(f"{schema_path}: schema root must be an object")
    assert_supported_schema(schema, registry=_schema_registry())
    return schema


def validate_trusted_instance(schema_path: Path, document: Any) -> None:
    """Validate an in-memory adapter document without serializing and re-reading it."""
    validate_instance(
        _trusted_schema(schema_path),
        document,
        registry=_schema_registry(),
    )


def validate_demo_fixtures() -> tuple[Path, ...]:
    """Validate both schemas and their corresponding demo fixtures."""
    validated: list[Path] = []
    for schema_path, fixture_path in CONTRACT_FIXTURES:
        validate_document(schema_path, fixture_path)
        validated.extend((schema_path, fixture_path))
    return tuple(validated)
