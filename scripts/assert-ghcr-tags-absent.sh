#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "usage: $0 IMAGE TAG [TAG ...]" >&2
  exit 2
fi

image=$1
shift
tags=("$@")
docker_bin=${DOCKER_BIN:-docker}

if [[ ! "$image" =~ ^[a-z0-9]+([._-][a-z0-9]+)*([/:][a-z0-9]+([._-][a-z0-9]+)*)+$ ]]; then
  echo "invalid OCI image name: $image" >&2
  exit 2
fi

for tag in "${tags[@]}"; do
  if [[ ! "$tag" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]]; then
    echo "invalid OCI tag: $tag" >&2
    exit 2
  fi

  ref="$image:$tag"
  set +e
  output=$("$docker_bin" buildx imagetools inspect "$ref" 2>&1)
  status=$?
  set -e

  if [[ $status -eq 0 ]]; then
    echo "refusing to overwrite workflow-treated immutable OCI tag: $ref" >&2
    exit 1
  fi

  normalized=$(printf '%s' "$output" | tr '[:upper:]' '[:lower:]')
  normalized_ref=$(printf '%s' "$ref" | tr '[:upper:]' '[:lower:]')
  case "$normalized" in
    "error: $normalized_ref: not found"|"$normalized_ref: not found")
      ;;
    *)
      echo "could not prove OCI tag absence for $ref; refusing to publish" >&2
      printf '%s\n' "$output" >&2
      exit 1
      ;;
  esac
done

echo "OCI registry preflight passed: requested tags are absent"
