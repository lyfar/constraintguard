import { execFileSync } from "node:child_process";
import { deepStrictEqual } from "node:assert";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const webRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = resolve(webRoot, "..");
const packageRoot = resolve(repoRoot, "crates/constraintguard-wasm/pkg");
const fixturePath = resolve(repoRoot, "fixtures/demo/impossible-triangle.graph.json");
const openmmSystemPath = resolve(repoRoot, "fixtures/openmm/impossible-triangle.system.xml");
const openmmPdbPath = resolve(repoRoot, "fixtures/openmm/impossible-triangle.pdb");
const issueSystemPath = resolve(repoRoot, "fixtures/openmm/issue-3603.system.xml");
const issuePdbPath = resolve(repoRoot, "fixtures/openmm/issue-3603.pdb");
const lammpsPath = resolve(repoRoot, "fixtures/lammps/two-bond-real.constraint.json");

const {
  default: init,
  analyze,
  analyze_openmm,
  import_openmm,
  import_openmm_analysis,
  import_lammps_fixture,
} = await import(resolve(packageRoot, "wasm.js"));
await init({
  module_or_path: readFileSync(resolve(packageRoot, "wasm_bg.wasm")),
});

const graph = readFileSync(fixturePath, "utf8");
const wasmResult = analyze(graph, "parity", "2026-07-28T00:00:00Z");
const nativeResult = execFileSync(
  "cargo",
  [
    "run",
    "--quiet",
    "--release",
    "-p",
    "constraintguard-core",
    "--example",
    "analyze",
    "--",
    fixturePath,
  ],
  { cwd: repoRoot, encoding: "utf8" },
).trim();

if (wasmResult !== nativeResult) {
  throw new Error("actual WASM package output differs from the native core");
}

if (JSON.parse(wasmResult).summary.status !== "fail") {
  throw new Error("impossible triangle did not fail through actual WASM");
}

const pythonOpenMM = JSON.parse(
  execFileSync(
    "uv",
    [
      "run",
      "--frozen",
      "python",
      "-c",
      `
import json
import sys
from pathlib import Path
from constraintguard.adapters.openmm import parse_openmm_system_with_pdb

system_path, pdb_path = map(Path, sys.argv[1:])
graph = parse_openmm_system_with_pdb(
    system_path.read_bytes(),
    pdb_path.read_bytes(),
    system_name=system_path.name,
    pdb_name=pdb_path.name,
    engine_version="8.5.2",
)
print(json.dumps(graph, separators=(",", ":"), sort_keys=True))
`,
      openmmSystemPath,
      openmmPdbPath,
    ],
    { cwd: repoRoot, encoding: "utf8" },
  ),
);
const wasmOpenMM = JSON.parse(
  import_openmm(
    readFileSync(openmmSystemPath, "utf8"),
    readFileSync(openmmPdbPath, "utf8"),
    "impossible-triangle.system.xml",
    "impossible-triangle.pdb",
    "8.5.2",
  ),
);
deepStrictEqual(wasmOpenMM, pythonOpenMM);

const issueSystem = readFileSync(issueSystemPath, "utf8");
const issuePdb = readFileSync(issuePdbPath, "utf8");
const analysisValidationScript = `
import sys
from constraintguard.adapters.openmm import parse_openmm_analysis_input
parse_openmm_analysis_input(
    sys.stdin.buffer.read(),
    open(sys.argv[1], "rb").read(),
    system_name="issue-3603.system.xml",
    pdb_name="issue-3603.pdb",
    openmm_version="8.5.2",
    platform="Reference",
    tolerance=sys.argv[2],
    particle_order_confirmed=True,
)
`;
function pythonRejectsAnalysis(system, tolerance) {
  try {
    execFileSync(
      "uv",
      ["run", "--frozen", "python", "-c", analysisValidationScript, issuePdbPath, tolerance],
      {
        cwd: repoRoot,
        encoding: "utf8",
        input: system,
        stdio: ["pipe", "pipe", "pipe"],
      },
    );
    return false;
  } catch {
    return true;
  }
}
function wasmRejectsAnalysis(system, tolerance) {
  try {
    import_openmm_analysis(
      system,
      issuePdb,
      "issue-3603.system.xml",
      "issue-3603.pdb",
      "8.5.2",
      "Reference",
      tolerance,
      true,
    );
    return false;
  } catch {
    return true;
  }
}
for (const tolerance of ["0", "1", "2", "1e-400", "1e1025"]) {
  if (
    !pythonRejectsAnalysis(issueSystem, tolerance) ||
    !wasmRejectsAnalysis(issueSystem, tolerance)
  ) {
    throw new Error(`Python/WASM tolerance rejection diverged for ${tolerance}`);
  }
}
for (const unattestedSystem of [
  issueSystem.replace('openmmVersion="8.5.2"', 'openmmVersion="8.5.1"'),
  issueSystem.replace(' openmmVersion="8.5.2"', ""),
]) {
  if (
    !pythonRejectsAnalysis(unattestedSystem, "0.001") ||
    !wasmRejectsAnalysis(unattestedSystem, "0.001")
  ) {
    throw new Error("Python/WASM serialized OpenMM version attestation diverged");
  }
}
const pythonIssueInput = JSON.parse(
  execFileSync(
    "uv",
    [
      "run",
      "--frozen",
      "python",
      "-c",
      `
import json
import sys
from pathlib import Path
from constraintguard.adapters.openmm import parse_openmm_analysis_input

system_path, pdb_path = map(Path, sys.argv[1:])
document = parse_openmm_analysis_input(
    system_path.read_bytes(),
    pdb_path.read_bytes(),
    system_name=system_path.name,
    pdb_name=pdb_path.name,
    openmm_version="8.5.2",
    platform="Reference",
    tolerance="0.001",
    particle_order_confirmed=True,
)
print(json.dumps(document, separators=(",", ":"), sort_keys=True))
`,
      issueSystemPath,
      issuePdbPath,
    ],
    { cwd: repoRoot, encoding: "utf8" },
  ),
);
const wasmIssueInput = JSON.parse(
  import_openmm_analysis(
    issueSystem,
    issuePdb,
    "issue-3603.system.xml",
    "issue-3603.pdb",
    "8.5.2",
    "Reference",
    "0.001",
    true,
  ),
);
deepStrictEqual(wasmIssueInput, pythonIssueInput);
const issueResult = JSON.parse(
  analyze_openmm(
    JSON.stringify(wasmIssueInput.graph),
    JSON.stringify(wasmIssueInput.analysis_context),
    "issue-parity",
    "2026-07-28T00:00:00Z",
  ),
);
if (
  issueResult.summary.status !== "warn" ||
  issueResult.summary.coverage.exact_complete_triangles_examined !== 2 ||
  issueResult.summary.coverage.openmm_bounded_hinge_components_recognized !== 1 ||
  issueResult.summary.coverage.openmm_hinge_numerical_screens_evaluated !== 1 ||
  issueResult.summary.coverage.openmm_hinge_static_warnings !== 0 ||
  issueResult.findings[0].evidence.result !== "risk-signal"
) {
  throw new Error("OpenMM #3603 analysis-input parity fixture did not emit its bounded warning");
}

const anglePeriodicSystem = issueSystem.replace(
  "<Forces/>",
  `<Forces>
    <Force forceGroup="0" name="HarmonicAngleForce" type="HarmonicAngleForce" usesPeriodic="0" version="2">
      <Angles>
        <Angle a="2.1" k="0" p1="0" p2="1" p3="3"/>
        <Angle a="2.2" k="0" p1="0" p2="2" p3="3"/>
      </Angles>
    </Force>
    <Force type="CustomBondForce" usesPeriodic="1"/>
  </Forces>`,
);
const temporaryPython = `
import json
import sys
from constraintguard.adapters.openmm import parse_openmm_analysis_input
document = parse_openmm_analysis_input(
    sys.stdin.buffer.read(),
    open(sys.argv[1], "rb").read(),
    system_name="angle-periodic.system.xml",
    pdb_name="issue-3603.pdb",
    openmm_version="8.5.2",
    platform="Reference",
    tolerance="0.001",
    particle_order_confirmed=True,
)
print(json.dumps(document, separators=(",", ":"), sort_keys=True))
`;
const pythonAnglePeriodic = JSON.parse(
  execFileSync("uv", ["run", "--frozen", "python", "-c", temporaryPython, issuePdbPath], {
    cwd: repoRoot,
    encoding: "utf8",
    input: anglePeriodicSystem,
  }),
);
const wasmAnglePeriodic = JSON.parse(
  import_openmm_analysis(
    anglePeriodicSystem,
    issuePdb,
    "angle-periodic.system.xml",
    "issue-3603.pdb",
    "8.5.2",
    "Reference",
    "0.001",
    true,
  ),
);
deepStrictEqual(wasmAnglePeriodic, pythonAnglePeriodic);
if (
  wasmAnglePeriodic.analysis_context.harmonic_angles.length !== 2 ||
  !wasmAnglePeriodic.analysis_context.uses_periodic_boundary_conditions
) {
  throw new Error("OpenMM angle/PBC analysis metadata was not preserved");
}

const pythonLammps = JSON.parse(
  execFileSync(
    "uv",
    [
      "run",
      "--frozen",
      "python",
      "-c",
      `
import json
import sys
from pathlib import Path
from constraintguard.adapters.lammps import parse_lammps_constraint_fixture

path = Path(sys.argv[1])
graph = parse_lammps_constraint_fixture(path.read_bytes(), name=path.name)
print(json.dumps(graph, separators=(",", ":"), sort_keys=True))
`,
      lammpsPath,
    ],
    { cwd: repoRoot, encoding: "utf8" },
  ),
);
const wasmLammps = JSON.parse(
  import_lammps_fixture(
    readFileSync(lammpsPath, "utf8"),
    "two-bond-real.constraint.json",
  ),
);
deepStrictEqual(wasmLammps, pythonLammps);

const coordinateCases = [
  "0",
  "-0",
  ".5",
  "-.5",
  "1e2",
  "-1.25E-2",
  "2.4e-323",
  "1e-10000",
  "1.7976931348623157e309",
  "1.23456789012345678901234567895",
  "01",
  "-01",
  "+0",
  "+1",
  "1.",
  "NaN",
  "1e10000",
  "1e+10000",
  "1e10001",
  "1e-10001",
];
const pythonCoordinateResults = JSON.parse(
  execFileSync(
    "uv",
    [
      "run",
      "--frozen",
      "python",
      "-c",
      `
import json
import sys
from pathlib import Path
from constraintguard.adapters.lammps import parse_lammps_constraint_fixture

path = Path(sys.argv[1])
values = json.loads(sys.argv[2])
results = []
for value in values:
    document = json.loads(path.read_text())
    document["atoms"][0]["position"][0] = value
    try:
        graph = parse_lammps_constraint_fixture(
            json.dumps(document).encode(), name="coordinate.constraint.json"
        )
        results.append({
            "ok": True,
            "coordinate": graph["atoms"][0]["position_nm"][0],
        })
    except (TypeError, ValueError):
        results.append({"ok": False})
print(json.dumps(results))
`,
      lammpsPath,
      JSON.stringify(coordinateCases),
    ],
    { cwd: repoRoot, encoding: "utf8" },
  ),
);
const wasmCoordinateResults = coordinateCases.map((value) => {
  const document = JSON.parse(readFileSync(lammpsPath, "utf8"));
  document.atoms[0].position[0] = value;
  try {
    const imported = JSON.parse(
      import_lammps_fixture(JSON.stringify(document), "coordinate.constraint.json"),
    );
    return { ok: true, coordinate: imported.atoms[0].position_nm[0] };
  } catch {
    return { ok: false };
  }
});
deepStrictEqual(wasmCoordinateResults, pythonCoordinateResults);

console.log(
  "actual WASM package matches native core, Python graph/context fixtures, and numeric grammar",
);
