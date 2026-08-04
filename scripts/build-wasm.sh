#!/bin/sh
set -eu

repo_root=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd -P)
wasm_pack_version=$(wasm-pack --version)

if [ "$wasm_pack_version" != "wasm-pack 0.15.0" ]; then
  printf 'wasm-pack 0.15.0 is required; found %s\n' "$wasm_pack_version" >&2
  exit 2
fi

# Release WASM can retain source paths even without debug information. Remap
# both the checkout and tool-cache roots so builds do not disclose a developer
# path and remain stable across checkout locations on the same runner platform.
build_user_root=$(python3 -c 'from pathlib import Path; print(Path.home())')
if [ -z "$build_user_root" ] || [ "$build_user_root" = "/" ]; then
  printf '%s\n' "Could not determine a safe build-user root for path remapping." >&2
  exit 2
fi

wasm_path_remaps="--remap-path-prefix=$repo_root=/workspace --remap-path-prefix=$build_user_root=/build-user"
if [ -n "${RUSTFLAGS:-}" ]; then
  export RUSTFLAGS="$RUSTFLAGS $wasm_path_remaps"
else
  export RUSTFLAGS="$wasm_path_remaps"
fi

wasm-pack build "$repo_root/crates/constraintguard-wasm" \
  --target web \
  --out-dir pkg \
  --out-name wasm \
  --scope constraintguard \
  --release \
  -- \
  --locked
