import pytest

from constraintguard.adapters.units import normalize_length


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [
        ("1.2300", "nm", "1.23"),
        ("1e-3", "nm", "0.001"),
        (".25", "angstrom", "0.025"),
        ("1000", "pm", "1"),
        ("0", "Å", "0"),
    ],
)
def test_normalizes_decimal_strings_exactly(value, unit, expected):
    assert normalize_length(value, unit) == expected


@pytest.mark.parametrize("value", ["-1", "nan", "inf", "1/2", " 1"])
def test_rejects_non_contract_decimals(value):
    with pytest.raises(ValueError, match="decimal"):
        normalize_length(value, "nm")


def test_rejects_unknown_unit():
    with pytest.raises(ValueError, match="unsupported length unit"):
        normalize_length("1", "bohr")
