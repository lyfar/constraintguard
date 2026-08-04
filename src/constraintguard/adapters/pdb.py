"""Bounded PDB coordinate ingestion for OpenMM System XML pairing."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from .units import length_scale


def parse_pdb_atoms(payload: bytes) -> tuple[list[str], list[list[str]], list[str]]:
    """Read ATOM/HETATM coordinates and explicit element columns from one PDB model."""
    try:
        lines = payload.decode("ascii").splitlines()
    except UnicodeDecodeError as error:
        raise ValueError("PDB input must be ASCII") from error

    elements: list[str] = []
    positions_nm: list[list[str]] = []
    labels: list[str] = []
    saw_model = False
    ended_model = False
    for line_number, line in enumerate(lines, start=1):
        record = line[:6].strip()
        if record == "MODEL":
            if saw_model or elements:
                raise ValueError("multiple PDB models are unsupported")
            saw_model = True
            continue
        if record == "ENDMDL":
            ended_model = True
            continue
        if record not in {"ATOM", "HETATM"}:
            continue
        if ended_model:
            raise ValueError("PDB atom records after ENDMDL are unsupported")
        if len(line) < 78:
            raise ValueError(f"PDB atom line {line_number} must include the element column")
        element = line[76:78].strip()
        if not element:
            raise ValueError(f"PDB atom line {line_number} has no explicit element")
        try:
            serial = int(line[6:11].strip())
        except ValueError as error:
            raise ValueError(f"PDB atom line {line_number} has an invalid serial") from error
        if serial != len(elements) + 1:
            raise ValueError(
                f"PDB atom line {line_number} serial must equal OpenMM particle index plus one"
            )
        if line[16] != " ":
            raise ValueError(f"PDB atom line {line_number} has an ambiguous alternate location")
        try:
            coordinates = [
                Decimal(line[start:end].strip()) for start, end in ((30, 38), (38, 46), (46, 54))
            ]
        except InvalidOperation as error:
            raise ValueError(f"PDB atom line {line_number} has invalid coordinates") from error
        if any(not coordinate.is_finite() for coordinate in coordinates):
            raise ValueError(f"PDB atom line {line_number} coordinates must be finite")
        scale = length_scale("angstrom")
        positions_nm.append([format(coordinate * scale, "f") for coordinate in coordinates])
        elements.append(element)
        atom_name = line[12:16].strip() or str(serial)
        residue = f"{line[17:20].strip()}{line[22:26].strip()}{line[26].strip()}"
        identity = (line[21].strip(), residue, atom_name)
        labels.append(":".join(component for component in identity if component))
    if not elements:
        raise ValueError("PDB input contains no ATOM or HETATM records")
    return elements, positions_nm, labels
