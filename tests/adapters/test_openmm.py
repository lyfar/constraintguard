import hashlib
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree

import pytest

from constraintguard.adapters import openmm
from constraintguard.adapters.openmm import (
    parse_openmm_analysis_input,
    parse_openmm_system_xml,
)
from constraintguard.contract_validation import ContractValidationError
from constraintguard.contracts import CONTRACTS, validate_trusted_instance

FIXTURES = Path(__file__).parents[2] / "fixtures"


def test_parses_system_xml_without_importing_openmm():
    payload = (FIXTURES / "openmm/impossible-triangle.system.xml").read_bytes()
    graph = parse_openmm_system_xml(
        payload,
        name="impossible-triangle.system.xml",
        engine_version="8.5.2",
        elements=["H", "H", "H"],
    )

    assert graph["schema_version"] == "constraintguard-graph-v0"
    assert graph["source"]["sha256"] == hashlib.sha256(payload).hexdigest()
    assert graph["source"]["engine_version"] == "8.5.2"
    assert [item["normalized_nm"] for item in graph["constraints"]] == ["1", "1", "3"]
    assert [atom["element"] for atom in graph["atoms"]] == ["H", "H", "H"]


def test_keeps_solver_instability_out_of_graph_contract():
    payload = (FIXTURES / "openmm/issue-3603.system.xml").read_bytes()
    graph = parse_openmm_system_xml(
        payload,
        name="issue-3603.system.xml",
        engine_version="8.5.2",
        positions_nm=[
            ["5.566", "7.728", "3.213"],
            ["5.494", "7.973", "3.631"],
            ["5.354", "7.788", "3.773"],
            ["5.295", "7.811", "4.307"],
        ],
    )

    assert len(graph["constraints"]) == 5
    assert "solver" not in graph
    assert graph["atoms"][0]["position_nm"] == [5.566, 7.728, 3.213]


def test_builds_separate_versioned_issue_3603_analysis_context():
    system = (FIXTURES / "openmm/issue-3603.system.xml").read_bytes()
    pdb = (FIXTURES / "openmm/issue-3603.pdb").read_bytes()
    document = parse_openmm_analysis_input(
        system,
        pdb,
        system_name="issue-3603.system.xml",
        pdb_name="issue-3603.pdb",
        openmm_version="8.5.2",
        platform="Reference",
        tolerance="0.001",
        particle_order_confirmed=True,
    )

    assert document["graph"]["schema_version"] == "constraintguard-graph-v0"
    context = document["analysis_context"]
    validate_trusted_instance(CONTRACTS / "openmm-analysis-context.schema.json", context)
    assert context["schema_version"] == "constraintguard-openmm-analysis-context-v0"
    assert [particle["mass_dalton"] for particle in context["particles"]] == ["50"] * 4
    assert context["positions"][0]["position_nm"] == [5.566, 7.728, 3.213]
    assert context["profile"] == {
        "openmm_version": "8.5.2",
        "serialized_openmm_version": "8.5.2",
        "platform": "Reference",
        "tolerance": "0.001",
        "inverse_matrix_element_cutoff": "0.02",
    }


def test_numerical_context_rejects_non_reference_platform():
    system = (FIXTURES / "openmm/issue-3603.system.xml").read_bytes()
    pdb = (FIXTURES / "openmm/issue-3603.pdb").read_bytes()
    with pytest.raises(ValueError, match="only the Reference platform"):
        parse_openmm_analysis_input(
            system,
            pdb,
            system_name="issue-3603.system.xml",
            pdb_name="issue-3603.pdb",
            openmm_version="8.5.2",
            platform="CPU",
            tolerance="0.001",
            particle_order_confirmed=True,
        )


@pytest.mark.parametrize("tolerance", ["0", "1", "2", "1e-400", "1e1025"])
def test_numerical_context_rejects_invalid_tolerances(tolerance):
    system = (FIXTURES / "openmm/issue-3603.system.xml").read_bytes()
    pdb = (FIXTURES / "openmm/issue-3603.pdb").read_bytes()
    with pytest.raises(ValueError, match="tolerance"):
        parse_openmm_analysis_input(
            system,
            pdb,
            system_name="issue-3603.system.xml",
            pdb_name="issue-3603.pdb",
            openmm_version="8.5.2",
            platform="Reference",
            tolerance=tolerance,
            particle_order_confirmed=True,
        )


@pytest.mark.parametrize("tolerance", ["0", "1", "2", "1e-400", "1e1025"])
def test_numerical_context_schema_rejects_invalid_tolerances(tolerance):
    system = (FIXTURES / "openmm/issue-3603.system.xml").read_bytes()
    pdb = (FIXTURES / "openmm/issue-3603.pdb").read_bytes()
    document = parse_openmm_analysis_input(
        system,
        pdb,
        system_name="issue-3603.system.xml",
        pdb_name="issue-3603.pdb",
        openmm_version="8.5.2",
        platform="Reference",
        tolerance="0.001",
        particle_order_confirmed=True,
    )
    context = deepcopy(document["analysis_context"])
    context["profile"]["tolerance"] = tolerance
    with pytest.raises(ContractValidationError):
        validate_trusted_instance(CONTRACTS / "openmm-analysis-context.schema.json", context)


@pytest.mark.parametrize(
    "system",
    [
        (FIXTURES / "openmm/issue-3603.system.xml")
        .read_bytes()
        .replace(b'openmmVersion="8.5.2"', b'openmmVersion="8.5.1"'),
        (FIXTURES / "openmm/issue-3603.system.xml")
        .read_bytes()
        .replace(b' openmmVersion="8.5.2"', b""),
    ],
)
def test_numerical_context_attests_serialized_openmm_version(system):
    pdb = (FIXTURES / "openmm/issue-3603.pdb").read_bytes()
    with pytest.raises(ValueError, match=r"serialized OpenMM version|XmlSerializer openmmVersion"):
        parse_openmm_analysis_input(
            system,
            pdb,
            system_name="issue-3603.system.xml",
            pdb_name="issue-3603.pdb",
            openmm_version="8.5.2",
            platform="Reference",
            tolerance="0.001",
            particle_order_confirmed=True,
        )


def test_numerical_context_requires_declared_openmm_852():
    system = (FIXTURES / "openmm/issue-3603.system.xml").read_bytes()
    pdb = (FIXTURES / "openmm/issue-3603.pdb").read_bytes()
    with pytest.raises(ValueError, match=r"requires declared version 8\.5\.2"):
        parse_openmm_analysis_input(
            system,
            pdb,
            system_name="issue-3603.system.xml",
            pdb_name="issue-3603.pdb",
            openmm_version="8.5.1",
            platform="Reference",
            tolerance="0.001",
            particle_order_confirmed=True,
        )


def test_accepts_standard_periodic_box_vectors():
    payload = b"""\
<System>
  <PeriodicBoxVectors>
    <A x="3.1" y="0" z="0"/>
    <B x="0" y="3.2" z="0"/>
    <C x="0" y="0" z="3.3"/>
  </PeriodicBoxVectors>
  <Particles><Particle mass="1"/><Particle mass="1"/></Particles>
  <Constraints><Constraint p1="0" p2="1" d=".1"/></Constraints>
</System>
"""
    graph = parse_openmm_system_xml(payload, name="periodic.system.xml", engine_version="8.5.1")

    assert len(graph["atoms"]) == 2
    assert graph["constraints"][0]["normalized_nm"] == "0.1"


def test_rejects_decimal_expansion_and_aggregate_output_amplification():
    single = (
        b'<System><Particles><Particle mass="1"/><Particle mass="1"/></Particles>'
        b'<Constraints><Constraint d="1e10000" p1="0" p2="1"/></Constraints></System>'
    )
    with pytest.raises(ValueError, match="decimal expansion"):
        parse_openmm_system_xml(single, name="expanded.xml", engine_version="8")

    constraints = b'<Constraint d="1e1000" p1="0" p2="1"/>' * 600
    aggregate = (
        b'<System><Particles><Particle mass="1"/><Particle mass="1"/></Particles>'
        b"<Constraints>" + constraints + b"</Constraints></System>"
    )
    with pytest.raises(ValueError, match="decimal output budget"):
        parse_openmm_system_xml(aggregate, name="aggregate.xml", engine_version="8")


def test_clears_unsupported_root_subtree_before_rejecting(monkeypatch):
    root = ElementTree.Element("System")
    unsupported = ElementTree.SubElement(root, "Unknown", {"large": "payload"})
    nested = ElementTree.SubElement(unsupported, "Nested", {"value": "retained"})
    ElementTree.SubElement(nested, "Leaf").text = "content"
    events = [
        ("start", root),
        ("start", unsupported),
        ("start", nested),
        ("start", nested[0]),
        ("end", nested[0]),
        ("end", nested),
        ("end", unsupported),
        ("end", root),
    ]
    monkeypatch.setattr(openmm.ElementTree, "iterparse", lambda *_args, **_kwargs: iter(events))

    with pytest.raises(ValueError, match="unsupported OpenMM System section"):
        parse_openmm_system_xml(b"<unused/>", name="bad.xml", engine_version="8.5.2")

    assert unsupported.attrib == {}
    assert list(unsupported) == []
    assert nested.attrib == {}
    assert list(nested) == []


@pytest.mark.parametrize(
    "payload, message",
    [
        (b"<NotSystem/>", "expected System root"),
        (
            b"<System><Particles/><Constraints/><Unknown/></System>",
            "unsupported OpenMM System section",
        ),
        (
            (
                b"<System><Particles><Particle mass='1'/></Particles>"
                b"<Constraints><Constraint p1='0' p2='4' d='1'/></Constraints></System>"
            ),
            "out of range",
        ),
        (b"<!DOCTYPE System><System/>", "DTD"),
        (
            (
                b"<System><PeriodicBoxVectors>"
                b"<A x='1' y='0' z='0'/><B x='0' y='1' z='0'/>"
                b"</PeriodicBoxVectors><Particles/><Constraints/></System>"
            ),
            "requires exactly A, B and C",
        ),
        (
            (
                b"<System><PeriodicBoxVectors>"
                b"<A x='NaN' y='0' z='0'/><B x='0' y='1' z='0'/>"
                b"<C x='0' y='0' z='1'/></PeriodicBoxVectors>"
                b"<Particles/><Constraints/></System>"
            ),
            "coordinates must be finite",
        ),
        (
            (
                b"<System><PeriodicBoxVectors>"
                b"<A x='1' y='0' z='0' extra='1'/><B x='0' y='1' z='0'/>"
                b"<C x='0' y='0' z='1'/></PeriodicBoxVectors>"
                b"<Particles/><Constraints/></System>"
            ),
            "requires exactly x, y and z",
        ),
    ],
)
def test_rejects_unsupported_or_invalid_xml(payload, message):
    with pytest.raises(ValueError, match=message):
        parse_openmm_system_xml(payload, name="bad.xml", engine_version="8.5.2")
