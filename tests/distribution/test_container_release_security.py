from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / ".github/workflows/container-release.yml").read_text()

TRIVY_ACTION = "aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25 # v0.36.0"


def _step(name: str, next_name: str) -> str:
    start = WORKFLOW.index(f"      - name: {name}")
    end = WORKFLOW.index(f"      - name: {next_name}", start)
    return WORKFLOW[start:end]


def test_container_bases_are_pinned_to_reviewed_alpine_indexes() -> None:
    containerfile = (ROOT / "Containerfile").read_text()

    assert (
        "FROM rust:1.96.0-alpine3.23@"
        "sha256:5dc2af9dd547c33f64d5fc1d299ab93b51f39eaa16c426c476b990ce6caf5b3e "
        "AS native-builder"
    ) in containerfile
    assert (
        "FROM python:3.12.13-alpine3.23@"
        "sha256:601d3d3797e90e2534782e69c85fafb7971b43f24c7b1b079b7e48dd435e458d "
        "AS runtime"
    ) in containerfile


def test_release_scans_both_smoked_child_manifests_before_promotion() -> None:
    amd64 = _step(
        "Scan exact manifest on linux/amd64 with Trivy",
        "Scan exact manifest on linux/arm64 with Trivy",
    )
    arm64 = _step(
        "Scan exact manifest on linux/arm64 with Trivy",
        "Re-prove final GHCR tags are absent",
    )

    arm_smoke = WORKFLOW.index("      - name: Smoke exact manifest on linux/arm64")
    amd_scan = WORKFLOW.index("      - name: Scan exact manifest on linux/amd64 with Trivy")
    arm_scan = WORKFLOW.index("      - name: Scan exact manifest on linux/arm64 with Trivy")
    absence_proof = WORKFLOW.index("      - name: Re-prove final GHCR tags are absent")
    promotion = WORKFLOW.index("      - name: Promote only the tested digest to final tags")
    assert arm_smoke < amd_scan < arm_scan < absence_proof < promotion

    expected_refs = {
        "amd64": "${{ env.IMAGE_NAME }}@${{ steps.platforms.outputs.amd64_digest }}",
        "arm64": "${{ env.IMAGE_NAME }}@${{ steps.platforms.outputs.arm64_digest }}",
    }
    for architecture, block in (("amd64", amd64), ("arm64", arm64)):
        assert f"uses: {TRIVY_ACTION}" in block
        assert "version: v0.73.0" in block
        assert f"image-ref: {expected_refs[architecture]}" in block
        assert "scan-type: image" in block
        assert 'exit-code: "1"' in block
        assert 'ignore-unfixed: "false"' in block
        assert "vuln-type: os,library" in block
        assert "severity: HIGH,CRITICAL" in block
        assert "scanners: vuln" in block

    assert WORKFLOW.count(f"uses: {TRIVY_ACTION}") == 2
