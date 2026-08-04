#!/usr/bin/env bash
set -euo pipefail

if [[ ${1:-} == api ]]; then
  case "${FAKE_GH_MODE:-}" in
    absent)
      printf '%s\n' '[[]]'
      ;;
    conflict)
      case "$*" in
        *"/versions?"*)
          printf '%s\n' '[[{"metadata":{"container":{"tags":["v0.2.0"]}}}]]'
          ;;
        *)
          printf '%s\n' '[[{"name":"constraintguard"}]]'
          ;;
      esac
      ;;
    api-error)
      echo "simulated GitHub API failure" >&2
      exit 1
      ;;
    schema-error)
      printf '%s\n' '{}'
      ;;
    *)
      echo "unknown fake mode" >&2
      exit 2
      ;;
  esac
  exit 0
fi

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
preflight="$repo_root/scripts/assert-ghcr-tags-absent.sh"

run_preflight() {
  FAKE_GH_MODE=$1 \
    GH_BIN="$0" \
    GH_TOKEN=fake-token \
    "$preflight" lyfar User constraintguard v0.2.0 sha-deadbeef
}

run_preflight absent >/dev/null

for mode in conflict api-error schema-error; do
  set +e
  run_preflight "$mode" >/dev/null 2>&1
  status=$?
  set -e
  if [[ $status -eq 0 ]]; then
    echo "GHCR preflight test failed: $mode unexpectedly passed" >&2
    exit 1
  fi
done

echo "GHCR tag preflight tests passed: absent, conflict, API error, schema error"
