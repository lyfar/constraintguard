# Slurm with Apptainer

Pull the official OCI image to a SIF on a connected login or staging node.
Run the SIF from shared storage on the compute node; do not ask every job to
contact GHCR.

```sh
apptainer pull constraintguard_v0.2.1.sif \
  docker://ghcr.io/lyfar/constraintguard:v0.2.1
chmod a-w constraintguard_v0.2.1.sif
```

For a repeatable run, resolve the release to a digest before conversion and
record both that digest and the SIF SHA-256. OCI-to-SIF conversion metadata can
vary between separate pulls, so retain the exact SIF used by the batch.

Save this as `constraintguard.sbatch` and adjust the resource and site paths:

```sh
#!/usr/bin/env bash
#SBATCH --job-name=constraintguard
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:10:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err

set -euo pipefail

: "${INPUT_DIR:?set INPUT_DIR to the prepared read-only input directory}"
: "${CG_SIF:?set CG_SIF to the staged ConstraintGuard SIF}"

artifact_dir="$SLURM_SUBMIT_DIR/constraintguard-artifacts/$SLURM_JOB_ID"
if [[ -e "$artifact_dir" ]]; then
  echo "refusing to reuse output directory: $artifact_dir" >&2
  exit 70
fi
install -d -m 0750 "$artifact_dir"

sha256sum "$CG_SIF" > "$artifact_dir/image.sha256"

set +e
apptainer exec \
  --cleanenv \
  --containall \
  --no-eval \
  --net --network none \
  --bind "$INPUT_DIR:/input:ro" \
  --bind "$artifact_dir:/output:rw" \
  "$CG_SIF" \
  /usr/local/bin/constraintguard \
    check openmm /input/system.xml \
      --pdb /input/positions.pdb \
      --engine-version 8.5.2 \
      --output /output/report.diagnostic.json
status=$?
set -e

printf '%s\n' "$status" > "$artifact_dir/exit-code.txt"

case "$status" in
  0|10) ;;
  *) exit "$status" ;;
esac
```

Submit with absolute, prevalidated paths:

```sh
export INPUT_DIR=/shared/project/run-017/inputs
export CG_SIF=/shared/containers/constraintguard_v0.2.1.sif
sbatch --export=INPUT_DIR,CG_SIF constraintguard.sbatch
```

The recipe accepts only pass (`0`) or warning (`10`). It retains the report,
scientific exit code, SIF hash, and Slurm stdout/stderr in job-specific paths.
Inputs remain read-only and outputs are never mixed with an earlier job.

`--cleanenv` prevents host Python settings from entering the container,
`--containall` removes automatic home and working-directory binds, and
`--net --network none` requests the non-privileged Apptainer network that
exposes loopback only. Cluster policy can disable user network namespaces; if
that option is unavailable, treat the missing isolation as a site prerequisite
and use a compute partition whose egress is blocked. Do not silently drop the
network flag in a workflow that claims offline execution.

The numeric Docker image user is not a portability problem in Apptainer:
normal Apptainer execution uses the submitting user. The container's pinned
`CONSTRAINTGUARD_NATIVE` environment still selects the embedded Rust analyzer.
