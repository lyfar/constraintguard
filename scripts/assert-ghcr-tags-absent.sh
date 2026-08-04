#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 4 ]]; then
  echo "usage: $0 OWNER OWNER_TYPE PACKAGE TAG [TAG ...]" >&2
  exit 2
fi
if [[ -z "${GH_TOKEN:-}" ]]; then
  echo "GH_TOKEN is required for a fail-closed GHCR preflight" >&2
  exit 2
fi

owner=$1
owner_type=$2
package=$3
shift 3
forbidden_tags=("$@")
gh_bin=${GH_BIN:-gh}

case "$owner_type" in
  User)
    package_scope="users/$owner"
    ;;
  Organization)
    package_scope="orgs/$owner"
    ;;
  *)
    echo "unsupported GitHub owner type: $owner_type" >&2
    exit 2
    ;;
esac

if [[ ! "$owner" =~ ^[A-Za-z0-9-]+$ ]] || [[ ! "$package" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "owner or package name is unsafe for a GitHub API path" >&2
  exit 2
fi

temporary=$(mktemp -d "${TMPDIR:-/tmp}/constraintguard-ghcr-preflight.XXXXXX")
cleanup() {
  rm -rf -- "$temporary"
}
trap cleanup EXIT

packages_json="$temporary/packages.json"
versions_json="$temporary/versions.json"

# --paginate --slurp saves every successful response page as one outer array.
# gh exits nonzero on authentication, transport, or HTTP errors; set -e makes
# each of those an immediate fail-closed release stop.
"$gh_bin" api --paginate --slurp \
  "/$package_scope/packages?package_type=container&per_page=100" \
  > "$packages_json"

package_present=$(
  python3 - "$packages_json" "$package" <<'PY'
import json
import sys
from pathlib import Path

pages = json.loads(Path(sys.argv[1]).read_text())
package = sys.argv[2]
if not isinstance(pages, list) or not all(isinstance(page, list) for page in pages):
    raise SystemExit("unexpected GitHub Packages pagination schema")

matches = 0
for page in pages:
    for item in page:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise SystemExit("unexpected GitHub Packages item schema")
        matches += item["name"] == package

if matches > 1:
    raise SystemExit(f"duplicate GitHub container package named {package}")
print("yes" if matches == 1 else "no")
PY
)

if [[ "$package_present" == no ]]; then
  echo "GHCR preflight passed: package does not exist, so requested tags are absent"
  exit 0
fi

"$gh_bin" api --paginate --slurp \
  "/$package_scope/packages/container/$package/versions?per_page=100" \
  > "$versions_json"

python3 - "$versions_json" "${forbidden_tags[@]}" <<'PY'
import json
import sys
from pathlib import Path

pages = json.loads(Path(sys.argv[1]).read_text())
forbidden = set(sys.argv[2:])
if not isinstance(pages, list) or not all(isinstance(page, list) for page in pages):
    raise SystemExit("unexpected GitHub package-version pagination schema")

published = set()
for page in pages:
    for item in page:
        if not isinstance(item, dict):
            raise SystemExit("unexpected GitHub package-version item schema")
        metadata = item.get("metadata")
        if not isinstance(metadata, dict):
            raise SystemExit("GitHub package version has no metadata object")
        container = metadata.get("container")
        if not isinstance(container, dict):
            raise SystemExit("GitHub container version has no container metadata")
        tags = container.get("tags")
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            raise SystemExit("GitHub container version has an invalid tag list")
        published.update(tags)

conflicts = sorted(forbidden & published)
if conflicts:
    raise SystemExit("refusing to overwrite workflow-treated immutable GHCR tag(s): " + ", ".join(conflicts))
PY

echo "GHCR preflight passed: requested tags are absent across all package-version pages"
