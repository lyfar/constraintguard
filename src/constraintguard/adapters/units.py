"""Exact decimal-string normalization for supported length units."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from math import isfinite

_DECIMAL = re.compile(r"^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?$")
_INPUT_DECIMAL = re.compile(
    r"^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?$|^\.[0-9]+(?:[eE][+-]?[0-9]+)?$"
)
_SIGNED_INPUT_DECIMAL = re.compile(
    r"^-?(?:(?:0|[1-9][0-9]*)(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$"
)
_NM_POWER_PER_UNIT = {
    "nm": 0,
    "nanometer": 0,
    "nanometers": 0,
    "angstrom": -1,
    "angstroms": -1,
    "Å": -1,
    "pm": -3,
    "picometer": -3,
    "picometers": -3,
}
_NM_PER_UNIT = {unit: Decimal((0, (1,), exponent)) for unit, exponent in _NM_POWER_PER_UNIT.items()}
MAX_DECIMAL_OUTPUT_CHARS = 1024 * 1024
_MAX_DECIMAL_CHARS_PER_VALUE = 1024
_MAX_COORDINATE_EXPONENT_ABS = 10_000


def canonical_decimal(value: Decimal) -> str:
    """Return a non-negative finite Decimal in schema-compatible plain notation."""
    if not value.is_finite() or value < 0:
        raise ValueError("length must be a finite non-negative decimal")
    if not value:
        return "0"
    exponent = value.as_tuple().exponent
    integer_digits = max(1, value.adjusted() + 1)
    fractional_digits = max(0, -exponent)
    if integer_digits + fractional_digits > _MAX_DECIMAL_CHARS_PER_VALUE:
        raise ValueError("decimal expansion exceeds the import limit")
    rendered = format(value, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    rendered = rendered or "0"
    if not _DECIMAL.fullmatch(rendered):
        raise ValueError(f"decimal cannot be represented by the graph contract: {rendered!r}")
    return rendered


def consume_decimal_output(used: int, *values: str) -> int:
    """Bound aggregate expanded decimal text emitted into a normalized graph."""
    used += sum(len(value) for value in values)
    if used > MAX_DECIMAL_OUTPUT_CHARS:
        raise ValueError(
            "decimal output budget exceeds the import limit of "
            f"{MAX_DECIMAL_OUTPUT_CHARS} characters"
        )
    return used


def normalize_length(value: str, unit: str) -> str:
    """Normalize an exact decimal string to nanometers without binary floats."""
    if not isinstance(value, str) or not _INPUT_DECIMAL.fullmatch(value):
        raise ValueError(f"unsupported decimal length: {value!r}")
    try:
        multiplier = _NM_PER_UNIT[unit]
    except KeyError as error:
        raise ValueError(f"unsupported length unit: {unit!r}") from error
    try:
        return canonical_decimal(Decimal(value) * multiplier)
    except InvalidOperation as error:
        raise ValueError(f"invalid decimal length: {value!r}") from error


def length_scale(unit: str) -> Decimal:
    """Return the exact nanometer scale for a supported unit."""
    try:
        return _NM_PER_UNIT[unit]
    except KeyError as error:
        raise ValueError(f"unsupported length unit: {unit!r}") from error


def normalize_coordinate(value: str, unit: str) -> float:
    """Convert a signed exact decimal coordinate at the JSON-number boundary."""
    if not isinstance(value, str) or not _SIGNED_INPUT_DECIMAL.fullmatch(value):
        raise ValueError(f"unsupported decimal coordinate: {value!r}")
    _, marker, exponent_text = value.lower().partition("e")
    exponent = int(exponent_text) if marker else 0
    if abs(exponent) > _MAX_COORDINATE_EXPONENT_ABS:
        raise ValueError(f"unsupported decimal coordinate: {value!r}")
    try:
        scale_power = _NM_POWER_PER_UNIT[unit]
    except KeyError as error:
        raise ValueError(f"unsupported length unit: {unit!r}") from error
    parsed = Decimal(value).as_tuple()
    if not isinstance(parsed.exponent, int):
        raise ValueError("coordinate must be finite")
    coordinate = Decimal((parsed.sign, parsed.digits, parsed.exponent + scale_power))
    if not coordinate.is_finite():
        raise ValueError("coordinate must be finite")
    rendered = float(coordinate)
    if not isfinite(rendered):
        raise ValueError("coordinate must be finite")
    return rendered
