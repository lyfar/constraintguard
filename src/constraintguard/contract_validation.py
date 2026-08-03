"""Dependency-free validator for the frozen ConstraintGuard schema subset."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

_SUPPORTED_KEYS = {
    "$id",
    "$ref",
    "$schema",
    "additionalProperties",
    "const",
    "enum",
    "exclusiveMinimum",
    "format",
    "items",
    "maxItems",
    "maxLength",
    "minItems",
    "minimum",
    "minLength",
    "pattern",
    "prefixItems",
    "properties",
    "required",
    "title",
    "type",
}
_SUPPORTED_TYPES = {
    "array",
    "boolean",
    "integer",
    "null",
    "number",
    "object",
    "string",
}
_RFC3339 = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}"
    r"(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)


class ContractValidationError(ValueError):
    """A frozen contract schema or instance is invalid."""


def _resolved_reference(
    schema: dict[str, Any],
    registry: Mapping[str, dict[str, Any]],
    path: str,
) -> tuple[str, dict[str, Any]] | None:
    reference = schema.get("$ref")
    if reference is None:
        return None
    if set(schema) != {"$ref"}:
        raise ContractValidationError(f"{path}: $ref siblings are not supported")
    if not isinstance(reference, str):
        raise ContractValidationError(f"{path}: $ref must be a string")
    target = registry.get(reference)
    if target is None:
        raise ContractValidationError(f"{path}: unknown $ref {reference!r}")
    return reference, target


def assert_supported_schema(
    schema: Any,
    path: str = "$",
    *,
    registry: Mapping[str, dict[str, Any]] | None = None,
    _seen_refs: frozenset[str] = frozenset(),
) -> None:
    """Reject contract changes outside the deliberately implemented subset."""
    if not isinstance(schema, dict):
        raise ContractValidationError(f"{path}: schema node must be an object")
    active_registry = registry or {}
    resolved = _resolved_reference(schema, active_registry, path)
    if resolved is not None:
        reference, target = resolved
        if reference in _seen_refs:
            raise ContractValidationError(f"{path}: cyclic $ref {reference!r}")
        assert_supported_schema(
            target,
            f"{path}.$ref",
            registry=active_registry,
            _seen_refs=_seen_refs | {reference},
        )
        return
    unsupported = sorted(set(schema) - _SUPPORTED_KEYS)
    if unsupported:
        raise ContractValidationError(
            f"{path}: unsupported schema keywords: {', '.join(unsupported)}"
        )
    schema_type = schema.get("type")
    declared_types = schema_type if isinstance(schema_type, list) else [schema_type]
    if schema_type is not None and (
        not declared_types
        or any(not isinstance(item, str) or item not in _SUPPORTED_TYPES for item in declared_types)
        or len(set(declared_types)) != len(declared_types)
    ):
        raise ContractValidationError(f"{path}: unsupported schema type {schema_type!r}")
    if "pattern" in schema:
        try:
            re.compile(schema["pattern"])
        except (TypeError, re.error) as error:
            raise ContractValidationError(f"{path}: invalid pattern: {error}") from error
    if schema.get("format") not in {None, "date-time"}:
        raise ContractValidationError(f"{path}: unsupported format {schema['format']!r}")
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        raise ContractValidationError(f"{path}.properties: must be an object")
    for name, child in properties.items():
        assert_supported_schema(
            child,
            f"{path}.properties.{name}",
            registry=active_registry,
            _seen_refs=_seen_refs,
        )
    if "items" in schema:
        assert_supported_schema(
            schema["items"],
            f"{path}.items",
            registry=active_registry,
            _seen_refs=_seen_refs,
        )
    prefix_items = schema.get("prefixItems", [])
    if not isinstance(prefix_items, list):
        raise ContractValidationError(f"{path}.prefixItems: must be an array")
    for index, child in enumerate(prefix_items):
        assert_supported_schema(
            child,
            f"{path}.prefixItems[{index}]",
            registry=active_registry,
            _seen_refs=_seen_refs,
        )


def _fail(path: str, message: str) -> None:
    raise ContractValidationError(f"{path}: {message}")


def _type_accepts(expected: str, value: Any) -> bool:
    return {
        "array": isinstance(value, list),
        "boolean": type(value) is bool,
        "integer": type(value) is int,
        "null": value is None,
        "number": type(value) in {int, float}
        and not isinstance(value, bool)
        and math.isfinite(value),
        "object": isinstance(value, dict),
        "string": isinstance(value, str),
    }[expected]


def _validate_type(expected: str, value: Any, path: str) -> None:
    if not _type_accepts(expected, value):
        _fail(path, f"expected {expected}")


def _validate_date_time(value: str, path: str) -> None:
    if not _RFC3339.fullmatch(value):
        _fail(path, "expected RFC 3339 date-time")
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ContractValidationError(f"{path}: invalid date-time: {error}") from error


def validate_instance(
    schema: dict[str, Any],
    value: Any,
    path: str = "$",
    *,
    registry: Mapping[str, dict[str, Any]] | None = None,
    _seen_refs: frozenset[str] = frozenset(),
) -> None:
    """Validate one JSON-compatible value against the supported schema subset."""
    active_registry = registry or {}
    resolved = _resolved_reference(schema, active_registry, path)
    if resolved is not None:
        reference, target = resolved
        if reference in _seen_refs:
            _fail(path, f"cyclic $ref {reference!r}")
        validate_instance(
            target,
            value,
            path,
            registry=active_registry,
            _seen_refs=_seen_refs | {reference},
        )
        return
    if "const" in schema and value != schema["const"]:
        _fail(path, f"expected constant {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        _fail(path, "value is not in the allowed enum")

    expected_type = schema.get("type")
    if isinstance(expected_type, list):
        if not any(_type_accepts(candidate, value) for candidate in expected_type):
            _fail(path, f"expected one of {', '.join(expected_type)}")
    elif expected_type is not None:
        _validate_type(expected_type, value, path)

    if isinstance(value, dict):
        required = schema.get("required", [])
        missing = [name for name in required if name not in value]
        if missing:
            _fail(path, f"missing required properties: {', '.join(missing)}")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = sorted(set(value) - set(properties))
            if extra:
                _fail(path, f"unexpected properties: {', '.join(extra)}")
        for name, child in properties.items():
            if name in value:
                validate_instance(
                    child,
                    value[name],
                    f"{path}.{name}",
                    registry=active_registry,
                    _seen_refs=_seen_refs,
                )

    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            _fail(path, "array is shorter than minItems")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            _fail(path, "array is longer than maxItems")
        prefix_items = schema.get("prefixItems", [])
        for index, child in enumerate(prefix_items):
            if index < len(value):
                validate_instance(
                    child,
                    value[index],
                    f"{path}[{index}]",
                    registry=active_registry,
                    _seen_refs=_seen_refs,
                )
        if "items" in schema:
            for index in range(len(prefix_items), len(value)):
                validate_instance(
                    schema["items"],
                    value[index],
                    f"{path}[{index}]",
                    registry=active_registry,
                    _seen_refs=_seen_refs,
                )

    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            _fail(path, "string is shorter than minLength")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            _fail(path, "string is longer than maxLength")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            _fail(path, "string does not match pattern")
        if schema.get("format") == "date-time":
            _validate_date_time(value, path)

    if type(value) in {int, float} and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            _fail(path, "number is below minimum")
        if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
            _fail(path, "number is not above exclusiveMinimum")
