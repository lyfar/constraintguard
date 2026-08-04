# GitHub Actions

This example runs a pinned ConstraintGuard OCI release without network access,
keeps the repository input directory read-only, and retains the diagnostic on
success or failure.

Use an exact image digest for a regulated or long-lived workflow. An exact
`vX.Y.Z` tag is shown below for readability.

```yaml
name: ConstraintGuard

on:
  workflow_dispatch:
  pull_request:
    paths:
      - "scientific-inputs/**"

permissions:
  contents: read

jobs:
  constraintguard:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1

      - name: Prepare a new output directory
        run: |
          test ! -e constraintguard-output
          install -d -m 0777 constraintguard-output

      - name: Check OpenMM input
        id: check
        shell: bash
        run: |
          set +e
          docker run --rm \
            --network none \
            --read-only \
            --tmpfs /tmp:rw,nosuid,nodev,noexec,size=64m \
            --cap-drop ALL \
            --security-opt no-new-privileges \
            --mount "type=bind,src=$PWD/scientific-inputs,dst=/input,readonly" \
            --mount "type=bind,src=$PWD/constraintguard-output,dst=/output" \
            ghcr.io/lyfar/constraintguard:v0.2.2 \
            check openmm /input/system.xml \
              --pdb /input/positions.pdb \
              --engine-version 8.5.2 \
              --output /output/report.diagnostic.json
          status=$?
          set -e

          printf '%s\n' "$status" > constraintguard-output/exit-code.txt
          printf '%s\n' 'ghcr.io/lyfar/constraintguard:v0.2.2' \
            > constraintguard-output/image.txt

          case "$status" in
            0|10) ;;
            *) exit "$status" ;;
          esac

      - name: Retain ConstraintGuard evidence
        if: always()
        uses: actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a # v7.0.1
        with:
          name: constraintguard-${{ github.run_id }}-${{ github.run_attempt }}
          path: constraintguard-output/
          if-no-files-found: error
          retention-days: 30
```

Exit `0` and exit `10` both produce a diagnostic and allow the step to
continue. Exact infeasibility (`20`), unsupported input (`30`), and internal
failure (`70`) fail the job. Do not replace the `case` with a blanket
`continue-on-error`; that would hide failed analysis and missing diagnostics.

If inputs cannot be published, use a private repository and review the
artifact access policy or run the same image on a private runner. GitHub logs
and uploaded artifacts are external storage even though the container itself
has no network.
