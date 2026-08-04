#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
dist="$repo_root/web/dist"

test -s "$dist/index.html"
test -d "$dist/assets"
cmp "$repo_root/web/public/_headers" "$dist/_headers"
cmp "$repo_root/THIRD_PARTY_NOTICES.md" "$repo_root/web/public/THIRD_PARTY_NOTICES.txt"
cmp "$repo_root/web/public/THIRD_PARTY_NOTICES.txt" "$dist/THIRD_PARTY_NOTICES.txt"

wasm_asset=
wasm_count=0
while IFS= read -r asset; do
  wasm_asset=$asset
  wasm_count=$((wasm_count + 1))
done < <(find "$dist/assets" -maxdepth 1 -type f -name '*.wasm' -print)

if [[ $wasm_count -ne 1 ]]; then
  echo "expected exactly one production WASM asset, found $wasm_count" >&2
  exit 1
fi

if [[ $(od -An -tx1 -N4 "$wasm_asset" | tr -d ' \n') != "0061736d" ]]; then
  echo "production WASM asset has an invalid magic header" >&2
  exit 1
fi

if ! cmp "$repo_root/crates/constraintguard-wasm/pkg/wasm_bg.wasm" "$wasm_asset"; then
  echo "production WASM asset differs from the parity-tested package" >&2
  exit 1
fi

echo "web artifacts verified: index, WASM, headers, and third-party notices"
