#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
run_e2e=false
if [[ ${1:-} == --with-e2e && $# -eq 1 ]]; then
  run_e2e=true
elif [[ $# -ne 0 ]]; then
  echo "usage: $0 [--with-e2e]" >&2
  exit 2
fi

checksum_file=$(mktemp "${TMPDIR:-/tmp}/constraintguard-wasm.XXXXXX")
cleanup() {
  rm -f -- "$checksum_file"
}
trap cleanup EXIT

cd "$repo_root"

scripts/build-wasm.sh
sha256sum \
  crates/constraintguard-wasm/pkg/wasm_bg.wasm \
  crates/constraintguard-wasm/pkg/wasm.js \
  crates/constraintguard-wasm/pkg/package.json \
  > "$checksum_file"

# Test the first build, then require the production build's repeated WASM
# generation to reproduce exactly the bytes that passed parity.
node web/scripts/wasm-parity.mjs
bun --cwd web build
sha256sum --check "$checksum_file"
scripts/verify-web-artifacts.sh

if [[ "$run_e2e" == true ]]; then
  bun --cwd web e2e
  sha256sum --check "$checksum_file"
  scripts/verify-web-artifacts.sh
fi

echo "WASM production verified: parity-tested package reproduced byte-for-byte"
