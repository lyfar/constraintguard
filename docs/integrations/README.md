# Integrations

ConstraintGuard integrations are thin local runners around the supported CLI.
They must not reinterpret diagnostics or convert parser failures into
scientific findings.

- [GitHub Actions](github-actions.md) runs the official OCI image with no
  network and uploads the report even when the gate fails.
- [Slurm with Apptainer](slurm-apptainer.md) converts a pinned OCI release to a
  local SIF before submission and writes each job into a new artifact folder.

For either environment:

1. mount inputs read-only;
2. write only to a new output location;
3. accept exit `0` or `10` only;
4. retain the diagnostic, exit code, image reference, and scheduler log; and
5. keep unpublished structures and credentials out of public CI artifacts.

See [Distribution](../distribution.md) for image provenance and supported
installation paths.
