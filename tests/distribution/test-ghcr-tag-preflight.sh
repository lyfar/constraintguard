#!/usr/bin/env bash
set -euo pipefail

if [[ ${1:-} == buildx ]]; then
  ref=${4:-missing-ref}
  case "${FAKE_DOCKER_MODE:-}" in
    absent)
      echo "ERROR: $ref: not found" >&2
      exit 1
      ;;
    manifest-unknown)
      echo "ERROR: manifest unknown: manifest unknown" >&2
      exit 1
      ;;
    registry-404)
      tag=${ref##*:}
      echo "ERROR: unexpected status from HEAD request to https://example.invalid/v2/app/manifests/$tag: 404 Not Found" >&2
      exit 1
      ;;
    wrong-ref-not-found)
      echo "ERROR: ghcr.io/lyfar/other-package:v0.2.1: not found" >&2
      exit 1
      ;;
    conflict)
      printf '%s\n' 'Name: ghcr.io/lyfar/constraintguard:v0.2.1'
      exit 0
      ;;
    second-conflict)
      case "$ref" in
        *:v0.2.1)
          echo "ERROR: $ref: not found" >&2
          exit 1
          ;;
        *)
          printf '%s\n' "Name: $ref"
          exit 0
          ;;
      esac
      ;;
    auth-error)
      echo "ERROR: unauthorized: authentication required" >&2
      exit 1
      ;;
    network-error)
      echo "ERROR: failed to do request: dial tcp: network is unreachable" >&2
      exit 1
      ;;
    ambiguous-not-found)
      echo "ERROR: credential helper not found" >&2
      exit 1
      ;;
    unrelated-404)
      echo "ERROR: unexpected status from HEAD request to https://proxy.invalid/login: 404 Not Found" >&2
      exit 1
      ;;
    *)
      echo "unknown fake Docker mode" >&2
      exit 2
      ;;
  esac
fi

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
preflight="$repo_root/scripts/assert-ghcr-tags-absent.sh"

run_preflight() {
  FAKE_DOCKER_MODE=$1 \
    DOCKER_BIN="$0" \
    "$preflight" \
    ghcr.io/lyfar/constraintguard \
    v0.2.1 \
    sha-deadbeef
}

run_preflight absent >/dev/null

for mode in \
  manifest-unknown \
  registry-404 \
  wrong-ref-not-found \
  conflict \
  second-conflict \
  auth-error \
  network-error \
  ambiguous-not-found \
  unrelated-404; do
  set +e
  run_preflight "$mode" >/dev/null 2>&1
  status=$?
  set -e
  if [[ $status -eq 0 ]]; then
    echo "OCI registry preflight test failed: $mode unexpectedly passed" >&2
    exit 1
  fi
done

echo "OCI tag preflight tests passed: missing signatures, existing tags, auth, network, ambiguous errors"
