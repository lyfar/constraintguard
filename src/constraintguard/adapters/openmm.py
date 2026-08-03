"""OpenMM System XML ingestion without importing OpenMM."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from io import BytesIO
from math import isfinite
from xml.etree import ElementTree

from ._common import source_record
from .pdb import parse_pdb_atoms
from .units import canonical_decimal, consume_decimal_output, normalize_length

_FORBIDDEN_XML = re.compile(rb"<!DOCTYPE|<!ENTITY", re.IGNORECASE)


def parse_openmm_system_xml(
    payload: bytes,
    *,
    name: str,
    engine_version: str,
    elements: Sequence[str] | None = None,
    positions_nm: Sequence[Sequence[str]] | None = None,
) -> dict[str, object]:
    """Parse the bounded Particles/Constraints subset of serialized System XML."""
    if _FORBIDDEN_XML.search(payload):
        raise ValueError("DTD and entity declarations are unsupported")
    root, particles_node, constraints_node, box_vectors_node = _parse_system_sections(payload)
    if root.tag != "System":
        raise ValueError(f"expected System root, found {root.tag!r}")

    if particles_node is None or constraints_node is None:
        raise ValueError("OpenMM System XML requires Particles and Constraints")
    if box_vectors_node is not None:
        _validate_periodic_box_vectors(box_vectors_node)
    if any(child.tag != "Particle" for child in particles_node):
        raise ValueError("unsupported element in OpenMM Particles")
    if any(child.tag != "Constraint" for child in constraints_node):
        raise ValueError("unsupported element in OpenMM Constraints")

    particle_masses = _parse_particle_masses(particles_node)
    particle_count = len(particle_masses)
    atom_elements = list(elements) if elements is not None else ["unknown"] * particle_count
    if len(atom_elements) != particle_count:
        raise ValueError("element count must match OpenMM particle count")
    if positions_nm is not None and len(positions_nm) != particle_count:
        raise ValueError("position count must match OpenMM particle count")
    if elements is not None:
        _validate_particle_mapping(particle_masses, atom_elements)

    atoms: list[dict[str, object]] = []
    for index, element in enumerate(atom_elements):
        if not isinstance(element, str) or not element:
            raise ValueError("atom elements must not be empty")
        atom: dict[str, object] = {"id": index, "element": element}
        if positions_nm is not None:
            position = positions_nm[index]
            if len(position) != 3:
                raise ValueError("each position must have three coordinates")
            try:
                decimal_position = [Decimal(coordinate) for coordinate in position]
            except (TypeError, ValueError) as error:
                raise ValueError("positions must contain decimal strings") from error
            if any(not coordinate.is_finite() for coordinate in decimal_position):
                raise ValueError("positions must be finite")
            atom["position_nm"] = [float(coordinate) for coordinate in decimal_position]
        atoms.append(atom)

    constraints: list[dict[str, object]] = []
    decimal_output = 0
    for index, node in enumerate(constraints_node):
        required = {"p1", "p2", "d"}
        if set(node.attrib) != required:
            raise ValueError(
                f"OpenMM constraint {index} requires exactly attributes {sorted(required)!r}"
            )
        try:
            atom_ids = [int(node.attrib["p1"]), int(node.attrib["p2"])]
        except ValueError as error:
            raise ValueError(f"OpenMM constraint {index} has invalid particle indices") from error
        if any(atom_id < 0 or atom_id >= particle_count for atom_id in atom_ids):
            raise ValueError(f"OpenMM constraint {index} particle index is out of range")
        if atom_ids[0] == atom_ids[1]:
            raise ValueError(f"OpenMM constraint {index} cannot be a self-constraint")
        original = canonical_decimal(Decimal(node.attrib["d"]))
        decimal_output = consume_decimal_output(decimal_output, original, original)
        constraints.append(
            {
                "id": f"openmm-constraint-{index}",
                "atom_ids": atom_ids,
                "original_value": original,
                "original_unit": "nm",
                "normalized_nm": normalize_length(original, "nm"),
            }
        )

    return {
        "schema_version": "constraintguard-graph-v0",
        "source": source_record(
            payload,
            name=name,
            format_name="openmm-system-xml",
            engine="OpenMM",
            engine_version=engine_version,
        ),
        "atoms": atoms,
        "constraints": constraints,
    }


def _parse_particle_masses(node: ElementTree.Element) -> list[float]:
    masses: list[float] = []
    for particle in node:
        if set(particle.attrib) != {"mass"} or list(particle):
            raise ValueError(
                "OpenMM Particle requires exactly one finite non-negative mass attribute"
            )
        try:
            mass_decimal = Decimal(particle.attrib["mass"])
        except InvalidOperation as error:
            raise ValueError(
                "OpenMM Particle mass must be a finite non-negative decimal"
            ) from error
        if not mass_decimal.is_finite() or mass_decimal < 0:
            raise ValueError("OpenMM Particle mass must be a finite non-negative decimal")
        mass = float(mass_decimal)
        if not isfinite(mass):
            raise ValueError("OpenMM Particle mass must be a finite non-negative decimal")
        masses.append(mass)
    return masses


def _validate_particle_mapping(masses: Sequence[float], elements: Sequence[str]) -> None:
    for index, (mass, element) in enumerate(zip(masses, elements, strict=True)):
        reference = _REFERENCE_ATOMIC_MASS.get(element.upper())
        if reference is None:
            raise ValueError(
                "PDB/OpenMM mass-element mapping cannot validate "
                f"particle {index}: unsupported element {element!r}. "
                "Use XML-only exact analysis or a same-topology PDB with "
                "standard compatible masses"
            )
        tolerance = max(reference * 0.02, 0.25)
        if abs(mass - reference) > tolerance:
            raise ValueError(
                "PDB/OpenMM mass-element mapping mismatch at "
                f"particle {index}: System mass {mass} is incompatible with "
                f"PDB element {element!r}. Use XML-only exact analysis or a "
                "same-topology PDB with standard compatible masses"
            )


_REFERENCE_ATOMIC_MASS = {
    "H": 1.008,
    "B": 10.81,
    "C": 12.011,
    "N": 14.007,
    "O": 15.999,
    "F": 18.998,
    "NA": 22.990,
    "MG": 24.305,
    "SI": 28.085,
    "P": 30.974,
    "S": 32.06,
    "CL": 35.45,
    "K": 39.098,
    "CA": 40.078,
    "V": 50.942,
    "MN": 54.938,
    "FE": 55.845,
    "CO": 58.933,
    "NI": 58.693,
    "CU": 63.546,
    "ZN": 65.38,
    "SE": 78.971,
    "BR": 79.904,
    "I": 126.904,
}


def _parse_system_sections(
    payload: bytes,
) -> tuple[
    ElementTree.Element,
    ElementTree.Element | None,
    ElementTree.Element | None,
    ElementTree.Element | None,
]:
    """Stream large ignored force sections while retaining the bounded graph sections."""
    allowed_root_children = {
        "PeriodicBoxVectors",
        "Particles",
        "Constraints",
        "Forces",
        "VirtualSites",
    }
    selected: dict[str, ElementTree.Element] = {}
    stack: list[ElementTree.Element] = []
    root: ElementTree.Element | None = None
    unsupported: set[str] = set()
    discarded_root_child: ElementTree.Element | None = None
    try:
        for event, node in ElementTree.iterparse(BytesIO(payload), events=("start", "end")):
            if event == "start":
                stack.append(node)
                if root is None:
                    root = node
                elif len(stack) == 2:
                    if node.tag not in allowed_root_children:
                        unsupported.add(node.tag)
                    if (
                        node.tag not in allowed_root_children
                        or node.tag in {"Forces", "VirtualSites"}
                        or node.tag in selected
                    ):
                        discarded_root_child = node
                    else:
                        selected[node.tag] = node
                continue

            if discarded_root_child is not None:
                node.clear()
            if node is discarded_root_child:
                discarded_root_child = None
            stack.pop()
    except ElementTree.ParseError as error:
        raise ValueError(f"invalid OpenMM System XML: {error}") from error

    if root is None:
        raise ValueError("invalid OpenMM System XML: no element found")
    if unsupported:
        raise ValueError(f"unsupported OpenMM System section(s): {sorted(unsupported)!r}")
    return (
        root,
        selected.get("Particles"),
        selected.get("Constraints"),
        selected.get("PeriodicBoxVectors"),
    )


def _validate_periodic_box_vectors(node: ElementTree.Element) -> None:
    """Accept only OpenMM's three finite Cartesian periodic-box vectors."""
    vectors = list(node)
    if [vector.tag for vector in vectors] != ["A", "B", "C"]:
        raise ValueError("OpenMM PeriodicBoxVectors requires exactly A, B and C")
    for vector in vectors:
        if set(vector.attrib) != {"x", "y", "z"} or list(vector):
            raise ValueError(
                f"OpenMM periodic box vector {vector.tag} requires exactly x, y and z attributes"
            )
        try:
            coordinates = [Decimal(vector.attrib[axis]) for axis in ("x", "y", "z")]
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"OpenMM periodic box vector {vector.tag} has invalid coordinates"
            ) from error
        if any(not coordinate.is_finite() for coordinate in coordinates):
            raise ValueError(f"OpenMM periodic box vector {vector.tag} coordinates must be finite")


def parse_openmm_system_with_pdb(
    system_payload: bytes,
    pdb_payload: bytes,
    *,
    system_name: str,
    pdb_name: str,
    engine_version: str,
) -> dict[str, object]:
    """Pair serialized System constraints with one bounded PDB coordinate model."""
    elements, positions_nm, labels = parse_pdb_atoms(pdb_payload)
    graph = parse_openmm_system_xml(
        system_payload,
        name=f"{system_name}+{pdb_name}",
        engine_version=engine_version,
        elements=elements,
        positions_nm=positions_nm,
    )
    for atom, label in zip(graph["atoms"], labels, strict=True):
        atom["label"] = label
    combined_payload = b"OpenMM System XML\0" + system_payload + b"\0PDB\0" + pdb_payload
    graph["source"] = source_record(
        combined_payload,
        name=f"{system_name}+{pdb_name}",
        format_name="openmm-system-xml+pdb",
        engine="OpenMM",
        engine_version=engine_version,
    )
    return graph


def parse_openmm_analysis_input(
    system_payload: bytes,
    pdb_payload: bytes,
    *,
    system_name: str,
    pdb_name: str,
    openmm_version: str,
    platform: str,
    tolerance: str,
    particle_order_confirmed: bool,
) -> dict[str, object]:
    """Build the separate v0 OpenMM numerical context without implementing math."""
    if not particle_order_confirmed:
        raise ValueError(
            "OpenMM numerical analysis requires an explicit declaration that PDB atom order "
            "matches System particle order"
        )
    if not openmm_version or not platform:
        raise ValueError("OpenMM version and platform must be declared")
    if platform != "Reference":
        raise ValueError("OpenMM numerical analysis v0 supports only the Reference platform")
    if openmm_version != "8.5.2":
        raise ValueError("OpenMM numerical analysis v0 requires declared version 8.5.2")
    try:
        tolerance_decimal = Decimal(tolerance)
    except InvalidOperation as error:
        raise ValueError("OpenMM tolerance must be a finite positive decimal") from error
    if not tolerance_decimal.is_finite() or not 0 < tolerance_decimal < 1:
        raise ValueError("OpenMM tolerance must be strictly between zero and one")
    tolerance_number = float(tolerance_decimal)
    tolerance_canonical = canonical_decimal(tolerance_decimal)
    if tolerance_number == 0.0 or not isfinite(tolerance_number) or len(tolerance_canonical) > 128:
        raise ValueError("OpenMM tolerance is outside the supported finite numeric range")

    graph = parse_openmm_system_with_pdb(
        system_payload,
        pdb_payload,
        system_name=system_name,
        pdb_name=pdb_name,
        engine_version=openmm_version,
    )
    root, particles_node, _, _ = _parse_system_sections(system_payload)
    serialized_version = root.attrib.get("openmmVersion")
    if serialized_version is None:
        raise ValueError("OpenMM numerical analysis requires XmlSerializer openmmVersion")
    if serialized_version != openmm_version:
        raise ValueError(
            f"serialized OpenMM version {serialized_version} does not match "
            f"declared version {openmm_version}"
        )
    if particles_node is None:
        raise ValueError("OpenMM System XML requires Particles")
    masses = [canonical_decimal(Decimal(particle.attrib["mass"])) for particle in particles_node]
    angles, virtual_site_count, uses_periodic = _parse_analysis_metadata(system_payload)
    positions = [
        {"atom_id": atom["id"], "position_nm": atom["position_nm"]} for atom in graph["atoms"]
    ]
    context = {
        "schema_version": "constraintguard-openmm-analysis-context-v0",
        "input_hashes": {
            "system_sha256": hashlib.sha256(system_payload).hexdigest(),
            "pdb_sha256": hashlib.sha256(pdb_payload).hexdigest(),
            "combined_sha256": graph["source"]["sha256"],
        },
        "profile": {
            "openmm_version": openmm_version,
            "serialized_openmm_version": serialized_version,
            "platform": platform,
            "tolerance": tolerance_canonical,
            "inverse_matrix_element_cutoff": "0.02",
        },
        "coordinate_mapping": "declared-particle-order",
        "particles": [
            {"atom_id": atom_id, "mass_dalton": mass} for atom_id, mass in enumerate(masses)
        ],
        "positions": positions,
        "harmonic_angles": angles,
        "virtual_site_count": virtual_site_count,
        "uses_periodic_boundary_conditions": uses_periodic,
    }
    return {
        "schema_version": "constraintguard-openmm-analysis-input-v0",
        "graph": graph,
        "analysis_context": context,
    }


def _parse_analysis_metadata(
    payload: bytes,
) -> tuple[list[dict[str, object]], int, bool]:
    """Stream only the angle/virtual-site/PBC metadata used by the bounded screen."""
    angles: list[dict[str, object]] = []
    virtual_site_count = 0
    uses_periodic = False
    stack: list[str] = []
    active_force: str | None = None
    try:
        for event, node in ElementTree.iterparse(BytesIO(payload), events=("start", "end")):
            if event == "start":
                stack.append(node.tag)
                if stack == ["System", "Forces", "Force"]:
                    active_force = node.attrib.get("type")
                    if not active_force:
                        raise ValueError("OpenMM Force requires a type attribute")
                    uses_periodic |= node.attrib.get("usesPeriodic") == "1"
                    if active_force == "NonbondedForce" and "method" in node.attrib:
                        uses_periodic |= int(node.attrib["method"]) >= 2
                    if active_force == "CustomNonbondedForce" and "method" in node.attrib:
                        uses_periodic |= int(node.attrib["method"]) == 2
                elif active_force == "HarmonicAngleForce" and stack[-5:] == [
                    "System",
                    "Forces",
                    "Force",
                    "Angles",
                    "Angle",
                ]:
                    required = {"a", "k", "p1", "p2", "p3"}
                    if set(node.attrib) != required:
                        raise ValueError(
                            "OpenMM HarmonicAngleForce angle requires exactly "
                            f"attributes {sorted(required)!r}"
                        )
                    angles.append(
                        {
                            "atom_ids": [
                                int(node.attrib["p1"]),
                                int(node.attrib["p2"]),
                                int(node.attrib["p3"]),
                            ],
                            "angle_radians": canonical_decimal(Decimal(node.attrib["a"])),
                            "force_constant": canonical_decimal(Decimal(node.attrib["k"])),
                        }
                    )
                elif len(stack) == 3 and stack[:2] == ["System", "VirtualSites"]:
                    virtual_site_count += 1
                continue

            if node.tag == "Force":
                active_force = None
            node.clear()
            stack.pop()
    except (ElementTree.ParseError, InvalidOperation, ValueError) as error:
        raise ValueError(f"invalid OpenMM analysis metadata: {error}") from error
    return angles, virtual_site_count, uses_periodic
