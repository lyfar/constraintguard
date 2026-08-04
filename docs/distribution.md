# Distribution

ConstraintGuard has two supported software distribution paths:

1. a tagged source checkout using the repository's pinned toolchain; and
2. the official OCI image at `ghcr.io/lyfar/constraintguard`.

The hosted static checker is an interface to a tagged build, not a package
manager distribution. A Python wheel, a PyPI release, Homebrew formulae, Conda
packages, and third-party images are not supported release artifacts. In
particular, `pip install constraintguard` is not a supported installation path.

## Tagged source

Use a release tag rather than an arbitrary archive when reproducibility
matters:

```sh
git clone https://github.com/lyfar/constraintguard.git
cd constraintguard
git checkout v0.2.3
mise install
uv sync --frozen
bun install --cwd web --frozen-lockfile --ignore-scripts
(cd web && bun x playwright install chromium)
mise run ci
```

`mise run ci-rust-python` covers Rust, Python, the native CLI, and the official
OCI build/smoke. `mise run ci-web` covers WASM, frontend, production artifacts,
and browser E2E. The browser gate requires Chromium; install the tested
Playwright browser before running it. `mise run oci-smoke` is the narrow OCI
rerun.

Run the source CLI with `uv run constraintguard`. The Python layer invokes the
release Rust analyzer. It accepts an explicit `--native-binary PATH` or the
`CONSTRAINTGUARD_NATIVE` environment variable; otherwise a source checkout asks
Cargo to refresh `target/release/constraintguard-cli`.

## Official OCI image

Each release tag matching `vMAJOR.MINOR.PATCH` (with an optional prerelease)
publishes a Linux `amd64` and `arm64` image under the exact release tag, such
as `v0.2.3`, and a `sha-<full-commit>` tag. For an annotated Git tag, the SHA
alias and OCI revision use the tag's peeled commit, not the tag-object SHA.
ConstraintGuard does not publish `latest` or moving minor aliases during the
alpha line. Record the image digest when repeatability matters.

Publication starts only after the repository's complete native and web CI
gates pass. The release job then pushes one untagged multi-architecture index
by digest, confirms that its only runtime platforms are `linux/amd64` and
`linux/arm64`, and resolves the two child manifest digests from that index. The
hardened OCI smoke pulls and runs each exact child digest on its named platform,
avoiding a shared-index reference collision in Docker's local image store. The
release lane then scans each child for `HIGH` and `CRITICAL` OS and library
vulnerabilities, including unfixed findings. Only the parent whose children
passed both smoke and security gates is copied to the release and commit tags;
a failed candidate never receives either final tag.

Those final tags are **workflow-treated as immutable**, not protected by a
GHCR registry immutability policy. A repository-wide queued release lock and
fail-closed authenticated registry checks refuse an existing tag after login,
before the build and again before alias creation. An administrator or another
credential with package-write access remains an external race and can still
mutate registry state. Alias creation is also not transactional: if only one
of the two aliases is published after an infrastructure failure, do not
blindly rerun the release. Inspect the existing alias and its attestations,
then add only the missing alias and only to the same tested digest.

GHCR creates a package with private visibility on its first publication. The
release maintainer must make `constraintguard` public in the package settings
before announcing the first image; later releases keep that visibility. Public
GHCR images can then be pulled anonymously.

```sh
docker pull ghcr.io/lyfar/constraintguard:v0.2.3
docker image inspect ghcr.io/lyfar/constraintguard:v0.2.3 \
  --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}'
```

The tag workflow attaches OCI source, revision, version, license, and creation
labels. It also publishes BuildKit max-mode provenance and an SPDX SBOM as OCI
attestations. Those records describe the build and contents; they do not expand
the scientific claims of the checker.

The image embeds the source adapter layer, frozen contracts and fixtures, and
the matching native Rust binary. Its entry point sets
`CONSTRAINTGUARD_NATIVE=/usr/local/libexec/constraintguard-cli`, so it never
needs Cargo at runtime. It runs as numeric user `65532`.

## Offline, read-only run

Mount scientific inputs read-only and use a new output directory. The CLI
needs a small writable `/tmp` for atomic publication, but the image root can
remain read-only and network access can be disabled:

```sh
test ! -e constraintguard-output
install -d -m 0777 constraintguard-output

set +e
docker run --rm \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=64m \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$PWD/inputs,dst=/input,readonly" \
  --mount "type=bind,src=$PWD/constraintguard-output,dst=/output" \
  ghcr.io/lyfar/constraintguard:v0.2.3 \
  check openmm /input/system.xml \
    --pdb /input/positions.pdb \
    --engine-version 8.5.2 \
    --output /output/report.diagnostic.json
status=$?
set -e

case "$status" in
  0|10) ;;
  *) exit "$status" ;;
esac
```

Code `0` means no covered violation was found; code `10` is a warning. Both
require review of the written diagnostic and its applicability counts. An
exact infeasibility exits `20` and should fail an allow-pass-or-warning gate.
Invalid input exits `30`; an internal tool failure exits `70`.

On Linux, the output bind must be writable by the image user. The permissive
mode above is appropriate for an isolated job directory; tighten ownership or
permissions after the container exits. Never mount an input directory as the
output destination.

## Build locally

```sh
scripts/smoke-oci.sh constraintguard:local
```

The smoke script always builds the current checkout by default, even when the
local tag already exists. Use `--no-build` only for an image already loaded in
the local image store, or `--pull` for a registry reference. `--platform
linux/amd64` and `--platform linux/arm64` select an explicit variant.

The script verifies the configured image user is non-root, the network
namespace exposes loopback only, and the root filesystem and inputs are
read-only. It exercises real pass, warning, exact-failure, and malformed cases
with exact exit codes `0`, `10`, `20`, and `30`, then validates every written
diagnostic.

## HPC and automation

- [GitHub Actions](integrations/github-actions.md)
- [Slurm with Apptainer](integrations/slurm-apptainer.md)

Both recipes treat only exit codes `0` and `10` as an accepted job, retain the
diagnostic artifact, and keep source inputs read-only.
