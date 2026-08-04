#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
image=constraintguard:smoke
image_set=false
mode=build
platform=

usage() {
  cat <<'EOF'
usage: scripts/smoke-oci.sh [--no-build | --pull] [--platform PLATFORM] [IMAGE]

By default the script rebuilds IMAGE from the current checkout before testing it.
--no-build tests an already-loaded local image. --pull pulls IMAGE before testing.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-build)
      mode=no-build
      shift
      ;;
    --pull)
      mode=pull
      shift
      ;;
    --platform)
      if [[ $# -lt 2 ]]; then
        echo "--platform requires a value" >&2
        usage >&2
        exit 2
      fi
      platform=$2
      shift 2
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    --*)
      echo "unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      if [[ "$image_set" == true ]]; then
        echo "only one IMAGE may be supplied" >&2
        usage >&2
        exit 2
      fi
      image=$1
      image_set=true
      shift
      ;;
  esac
done

case "$mode" in
  build)
    build_command=(docker build)
    if [[ -n "$platform" ]]; then
      build_command+=(--platform "$platform")
    fi
    "${build_command[@]}" \
      --file "$repo_root/Containerfile" \
      --tag "$image" \
      "$repo_root"
    ;;
  pull)
    pull_command=(docker pull)
    if [[ -n "$platform" ]]; then
      pull_command+=(--platform "$platform")
    fi
    "${pull_command[@]}" "$image"
    ;;
  no-build)
    if ! docker image inspect "$image" >/dev/null 2>&1; then
      echo "OCI smoke failed: local image is absent; use --pull or omit --no-build" >&2
      exit 1
    fi
    ;;
esac

temporary=$(mktemp -d "${TMPDIR:-/tmp}/constraintguard-oci-smoke.XXXXXX")
output_dir="$temporary/output"
malformed_input_dir="$temporary/malformed-input"
cleanup() {
  chmod 0700 "$malformed_input_dir" 2>/dev/null || true
  rm -rf -- "$temporary"
}
trap cleanup EXIT

mkdir "$output_dir"
mkdir "$malformed_input_dir"
chmod 0777 "$output_dir"
printf '%s\n' '<System' > "$malformed_input_dir/malformed.system.xml"
chmod 0444 "$malformed_input_dir/malformed.system.xml"
chmod 0555 "$malformed_input_dir"

runtime=(
  --rm
  --network none
  --read-only
  --tmpfs "/tmp:rw,nosuid,nodev,noexec,size=64m"
  --cap-drop ALL
  --security-opt no-new-privileges
)
if [[ -n "$platform" ]]; then
  runtime+=(--platform "$platform")
fi

container_uid=$(docker run "${runtime[@]}" --entrypoint /usr/bin/id "$image" -u)
if [[ "$container_uid" == "0" ]]; then
  echo "OCI smoke failed: image runs as root" >&2
  exit 1
fi

docker run "${runtime[@]}" --entrypoint python3 "$image" -c \
  'import socket; assert {name for _, name in socket.if_nameindex()} == {"lo"}'
docker run "${runtime[@]}" --entrypoint /bin/sh "$image" -c \
  'if touch /work/rootfs-must-stay-read-only 2>/dev/null; then exit 1; fi'
docker run "${runtime[@]}" --entrypoint /bin/sh "$image" -c \
  'test "$CONSTRAINTGUARD_NATIVE" = /usr/local/libexec/constraintguard-cli && test -x "$CONSTRAINTGUARD_NATIVE"'
docker run "${runtime[@]}" "$image" --version

scientific_inputs=(
  "$repo_root/fixtures/corpus/smoke/feasible-triangle.system.xml"
  "$repo_root/fixtures/corpus/smoke/feasible-triangle.pdb"
  "$repo_root/fixtures/openmm/degenerate-linear.system.xml"
  "$repo_root/fixtures/openmm/degenerate-linear.pdb"
  "$repo_root/fixtures/openmm/impossible-triangle.system.xml"
  "$repo_root/fixtures/openmm/impossible-triangle.pdb"
)
fixture_hashes_before=$(sha256sum "${scientific_inputs[@]}")
malformed_hash_before=$(sha256sum "$malformed_input_dir/malformed.system.xml")

run_case() {
  local name=$1
  local expected=$2
  local input_mount=$3
  local system=$4
  local pdb=${5:-}
  local command=(
    check openmm "$system"
    --engine-version 8.5.2
    --output "/output/$name.diagnostic.json"
  )
  if [[ -n "$pdb" ]]; then
    command+=(--pdb "$pdb")
  fi

  local status
  set +e
  docker run "${runtime[@]}" \
    --mount "type=bind,src=$input_mount,dst=/input,readonly" \
    --mount "type=bind,src=$output_dir,dst=/output" \
    "$image" "${command[@]}"
  status=$?
  set -e

  if [[ $status -ne $expected ]]; then
    echo "OCI smoke failed: $name exited $status instead of $expected" >&2
    exit 1
  fi
}

run_case \
  pass 0 "$repo_root/fixtures/corpus/smoke" \
  /input/feasible-triangle.system.xml /input/feasible-triangle.pdb
run_case \
  warn 10 "$repo_root/fixtures/openmm" \
  /input/degenerate-linear.system.xml /input/degenerate-linear.pdb
run_case \
  fail 20 "$repo_root/fixtures/openmm" \
  /input/impossible-triangle.system.xml /input/impossible-triangle.pdb
run_case \
  malformed 30 "$malformed_input_dir" \
  /input/malformed.system.xml

for name in pass warn fail; do
  test -s "$output_dir/$name.diagnostic.json"
  docker run "${runtime[@]}" \
    --mount "type=bind,src=$output_dir,dst=/output,readonly" \
    "$image" validate result "/output/$name.diagnostic.json"
done

test ! -e "$output_dir/malformed.diagnostic.json"
test "$fixture_hashes_before" = "$(sha256sum "${scientific_inputs[@]}")"
test "$malformed_hash_before" = "$(sha256sum "$malformed_input_dir/malformed.system.xml")"

echo "OCI smoke passed: non-root, loopback-only, read-only root/inputs, exact exits 0/10/20/30"
