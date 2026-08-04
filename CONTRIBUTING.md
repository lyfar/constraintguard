# Contributing

ConstraintGuard welcomes bug reports, bounded scientific checks, fixtures,
documentation, and test improvements.

## Before changing code

Read `CONTEXT.md`, `AGENTS.md`, and the relevant ADR. Open an issue before a
large adapter, contract, or predicate change so contributors can agree on the
scope and oracle.

Scientific additions need:

- a precise input and applicability contract;
- an exact, static, or numerical classification;
- an oracle independent from the new implementation;
- pass, boundary, failure, malformed, and unsupported cases;
- source URL, immutable revision, license, retrieval date, and SHA-256 for
  imported evidence;
- honest report text for no-finding and inconclusive outcomes.

Do not broaden a claim from a fixture or benchmark result. Controlled
mutations stay outside the valid-public denominator.

Use the worked routes for [adding an adapter](docs/contributing/adapters.md)
and [adding a predicate](docs/contributing/predicates.md). They name the exact
ownership, fixture, contract, and parity seams.

## Development setup

```sh
mise install
uv sync
bun install --cwd web --frozen-lockfile --ignore-scripts
(cd web && bun x playwright install chromium)
mise run ci
```

The full gate requires a running Docker-compatible engine and the Playwright
Chromium build installed above.

Run narrow subsystem checks while working. Run the full gate before requesting
review. Report any skipped check and its missing prerequisite.

Useful commands:

```sh
cargo test --workspace
uv run pytest
bun run --cwd web lint
bun run --cwd web typecheck
bun run --cwd web test
bun run --cwd web wasm:parity
bun run --cwd web build
```

## Pull requests

- Keep each pull request focused on one reason to change.
- Add tests that fail without the change.
- Update contracts and fixtures in the same change as behavior they define.
- Preserve native/WASM parity and fail-closed parsing.
- Avoid input-bearing network requests in the static app.
- Link benchmark or provenance receipts when a claim depends on them.

Maintainers may ask for a smaller claim or a separate experimental flag when
the oracle does not support a release guarantee.

## Licenses

Code and documentation contributions use Apache-2.0 under the repository
license. Project-authored fixture contributions under `fixtures/` use CC0-1.0.
Submit only material that you have the right to contribute, and record any
third-party terms in the provenance and notice files.

Follow `CODE_OF_CONDUCT.md` in project spaces.
Support scope and response expectations are in [SUPPORT.md](SUPPORT.md).
