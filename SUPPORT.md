# Support

ConstraintGuard is experimental open-source software maintained on a
best-effort basis. There is no response-time, availability, or scientific
review service-level agreement.

## Where to ask

- Use the bug issue form for reproducible software defects.
- Use the scientific correctness form for a disputed predicate result,
  applicability rule, or independent oracle.
- Use a private GitHub security advisory for an unpatched vulnerability.
- Use a focused pull request for a proposed fix after reading the contributor
  guides.

Search existing issues before opening a report. Include the exact source
revision or OCI digest, execution surface, command, exit code, redacted logs,
and the smallest redistributable reproduction.

## Data boundary

Do not upload unpublished structures, molecular data you cannot redistribute,
credentials, personal data, clinical records, or proprietary simulation input.
Replace them with a minimal authored fixture whenever possible. Public issues,
Actions logs, and uploaded artifacts are external publication surfaces.

Maintainers cannot accept private scientific inputs for routine debugging and
cannot validate biological, therapeutic, or clinical conclusions. A
ConstraintGuard diagnostic covers only the named predicates and recorded
applicability counts.

## Supported releases

The latest tagged alpha is the supported line for bug and security fixes.
Source tags and official GHCR images are the supported distributions. Python
wheels and PyPI packages are not supported. See [Versioning](docs/versioning.md)
for compatibility promises and [Distribution](docs/distribution.md) for the
runtime contract.
