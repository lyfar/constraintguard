# Versioning and compatibility

ConstraintGuard uses semantic release tags of the form `vMAJOR.MINOR.PATCH`.
The project is in the `0.x` alpha line: interfaces are bounded and versioned,
but incompatible changes can occur in a minor release.

## Supported line

The latest tagged alpha receives bug and security fixes. Older source tags and
exact OCI tags remain available as historical artifacts but may remain
unpatched. The hosted static checker follows the currently deployed tagged
revision.

Official release distributions are tagged source and the matching GHCR OCI
image. A wheel/PyPI interface is not supported, even if packaging metadata can
produce a local development wheel.

## Compatibility units

| Surface | Compatibility policy during `0.x` |
| --- | --- |
| JSON contracts | `schema_version` identifies the contract. Unknown versions fail closed. An incompatible envelope or meaning requires a new schema version. |
| CLI commands | Patch releases preserve documented commands, required arguments, and exit meanings. A removal or incompatible argument change requires a minor release. |
| Exit codes | `0`, `10`, `20`, `30`, and `70` keep the meanings documented in `docs/cli.md` throughout `0.x`. |
| Adapters | Patch releases may reject an input previously accepted only to close unsafe, ambiguous, or incorrectly claimed behavior. New accepted syntax or an intentional boundary change requires a minor release and updated fixtures. |
| Predicates | The predicate name, applicability rule, classification, and algorithm version form one compatibility unit. A semantic change requires a new identifier or minor release plus a new receipt. |
| OCI image | Exact `vX.Y.Z` and peeled `sha-<full-commit>` aliases are workflow-treated as immutable: the release lane refuses existing tags, but GHCR does not enforce registry immutability against external writers. Alpha releases do not publish `latest` or moving minor aliases. Both `linux/amd64` and `linux/arm64` child manifest digests are bound to one candidate index, hardened-smoked, and scanned for `HIGH`/`CRITICAL` OS and library findings before alias publication. |
| Browser | Exported diagnostics remain governed by their JSON schema version. UI layout and explanatory copy may change in patches when contract meaning does not. |

## Release levels

- **Patch:** bug, security, documentation, or packaging fix that preserves the
  compatibility units above. A fail-closed parser correction can narrow an
  accidentally accepted input and must be called out.
- **Minor:** new adapter or predicate, expanded accepted syntax, new contract
  version, or incompatible alpha interface change.
- **Major:** a stable compatibility boundary or a deliberate break from a
  previously stable major line.

Every release note must name supported inputs and predicates, tested platforms,
contract versions, known gaps, and revision-bound evidence. A release can ship
negative or partial scientific results. It must not reuse an older corpus
receipt as evidence for changed code.

## Deprecation

During `0.x`, a planned removal should be announced in one minor release when
practical. Security, privacy, data-corruption, or false-scientific-result risks
may require immediate fail-closed removal. The release note must state the old
behavior, the risk, and the supported replacement or explicit absence of one.
