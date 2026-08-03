import { createHash } from "node:crypto";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import lock from "../bun.lock";

type PackageMetadata = {
  dependencies?: Record<string, string>;
  optionalDependencies?: Record<string, string>;
};

type LockEntry = [string, string | object, PackageMetadata?, string?];

const here = dirname(fileURLToPath(import.meta.url));
const webRoot = resolve(here, "..");
const repoRoot = resolve(webRoot, "..");
const output = process.argv[2];
if (!output) {
  throw new Error("usage: bun scripts/bun-dependency-inventory.ts OUTPUT.json");
}

const packages = lock.packages as Record<string, LockEntry>;
const roots = Object.keys(lock.workspaces[""].dependencies).sort();
type QueuedPackage = { name: string; key: string; direct: boolean };

function packageKey(name: string, parentKey?: string): string {
  const candidates = parentKey
    ? [`${parentKey}/${name}`, name]
    : [`constraintguard-web/${name}`, name];
  const key = candidates.find((candidate) => packages[candidate]);
  if (!key) {
    throw new Error(
      `production dependency ${name} has no lock entry (tried ${candidates.join(", ")})`,
    );
  }
  return key;
}

const queue: QueuedPackage[] = roots.map((name) => ({
  name,
  key: packageKey(name),
  direct: true,
}));
const visited = new Set<string>();
const graph: QueuedPackage[] = [];

while (queue.length > 0) {
  const current = queue.shift();
  if (!current || visited.has(current.key)) continue;
  const entry = packages[current.key];
  visited.add(current.key);
  graph.push(current);
  const metadata = entry[2] ?? {};
  for (const child of Object.keys({
    ...(metadata.dependencies ?? {}),
    ...(metadata.optionalDependencies ?? {}),
  }).sort()) {
    const key = packageKey(child, current.key);
    if (!visited.has(key)) queue.push({ name: child, key, direct: false });
  }
}

function resolvedVersion(resolution: string): string {
  if (resolution.includes("@file:")) return "local-file";
  const at = resolution.lastIndexOf("@");
  return at >= 0 ? resolution.slice(at + 1) : resolution;
}

function packageMetadata(name: string, resolution: string): Record<string, unknown> {
  const candidates = [
    resolve(webRoot, "node_modules", name, "package.json"),
    resolve(repoRoot, "node_modules", name, "package.json"),
  ];
  if (name === "@constraintguard/wasm") {
    candidates.unshift(resolve(repoRoot, "crates/constraintguard-wasm/pkg/package.json"));
  }
  const store = resolve(repoRoot, "node_modules/.bun");
  const version = resolvedVersion(resolution);
  const prefix = `${name.replaceAll("/", "+")}@${version}`;
  try {
    for (const directory of readdirSync(store).filter((entry) => entry.startsWith(prefix)).sort()) {
      candidates.push(resolve(store, directory, "node_modules", name, "package.json"));
    }
  } catch {
    // A missing Bun install is represented by UNKNOWN licenses below.
  }
  for (const candidate of candidates) {
    try {
      return JSON.parse(readFileSync(candidate, "utf8")) as Record<string, unknown>;
    } catch {
      // Try the next install location.
    }
  }
  return {};
}

const components = graph
  .sort((left, right) => left.key.localeCompare(right.key))
  .map(({ name, key, direct }) => {
    const entry = packages[key];
    const metadata = packageMetadata(name, entry[0]);
    const license =
      typeof metadata.license === "string" && metadata.license.trim()
        ? metadata.license.trim()
        : "UNKNOWN";
    return {
      name,
      lock_key: key,
      version: resolvedVersion(entry[0]),
      resolution: entry[0],
      integrity: typeof entry[3] === "string" ? entry[3] : null,
      license,
      direct,
    };
  });

const lockBytes = readFileSync(resolve(webRoot, "bun.lock"));
const inventory = {
  schema_version: "constraintguard-dependency-inventory-v0",
  classification: "dependency_inventory_not_sbom",
  note:
    "Bun does not provide the trusted CycloneDX path used for Python and Rust here. " +
    "This is a deterministic production dependency inventory derived from bun.lock; it is not an SBOM.",
  scope: "web production dependencies and production optional dependencies",
  lockfile: {
    path: "web/bun.lock",
    workspace: ".",
    sha256: createHash("sha256").update(lockBytes).digest("hex"),
  },
  component_count: components.length,
  unknown_license_count: components.filter((component) => component.license === "UNKNOWN").length,
  components,
};

writeFileSync(resolve(output), `${JSON.stringify(inventory, null, 2)}\n`);
