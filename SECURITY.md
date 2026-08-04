# Security policy

## Supported versions

The latest tagged alpha receives security fixes. Older tags may remain
unpatched. The project is experimental and is not approved for safety-critical
or clinical decisions.

## Reporting a vulnerability

Use a [private GitHub security
advisory](https://github.com/lyfar/constraintguard/security/advisories/new).
Do not open a public issue for an unpatched vulnerability.

Include:

- the affected revision and execution surface;
- a minimal reproduction or malformed input;
- the observed impact;
- whether the report involves input egress, parser exhaustion, path handling,
  dependency compromise, or incorrect security UI.

Remove molecular data, credentials, unpublished structures, and personal data
from reports. The maintainers will confirm receipt, assess the affected scope,
and coordinate disclosure after a fix or documented mitigation exists.

Scientific correctness reports without a security impact can use a public
issue. Describe the exact predicate, operands, expected result, and independent
oracle.

## OCI release gate

The release lane resolves the candidate index to exact `linux/amd64` and
`linux/arm64` child manifests. Both children must pass the hardened runtime
smoke and a pinned Trivy scan for `HIGH` and `CRITICAL` OS and library
findings, including unfixed findings, before the parent receives public release
aliases. A passing scan describes one scanner/database revision; it is not a
claim that the image has no security risk.

## Security boundary

The static browser app aims to keep scientific inputs in browser memory and
local downloads. This boundary does not cover browser extensions, the host
operating system, a compromised dependency, or files that a user exports.
Release no-egress receipts apply to the tested build and scenarios only.

The current Content Security Policy permits `unsafe-inline` for the pre-paint
theme bootstrap and styles, and `unsafe-eval` for bundled 3Dmol behavior. These
compatibility exceptions weaken injection defense even though the application
has no input-upload backend. Treat removal of either exception as a security
improvement that still requires the production 3D viewer and no-egress tests.
