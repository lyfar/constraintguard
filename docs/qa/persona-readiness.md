# Synthetic persona readiness audit

Date: 2026-08-04

This is a structured synthetic review, not user research and not evidence of real adoption. Each
persona was asked three questions: can I tell what the tool does, can I complete my first useful
task, and can I tell what the result does not mean?

| Persona | First task | v0.1 blocker | v0.2 response | Remaining boundary |
| --- | --- | --- | --- | --- |
| OpenMM computational chemist | Export one System/PDB pair and check it before `Context`. | Landing started with input jargon; no export recipe or mapping back to residues. | Plain purpose statement, five-minute export guide, explicit XML/PDB choice, chain/residue/atom labels, issue-3603 walkthrough. | Ambiguous HMR, virtual-site, isotope, and coarse-grained mappings remain XML-only. |
| Research software engineer | Add preflight to CI or a cluster batch. | Source-only install, no container, no CI/Slurm recipe, incomplete batch contracts. | Non-root OCI image, GitHub Actions and Apptainer recipes, stable exits, versioned batch summary/error schemas, human stderr summary. | Wheel/PyPI remain unsupported; only the latest alpha is supported. |
| Scientific contributor | Add one adapter or predicate without changing claim semantics accidentally. | CONTRIBUTING named principles but not the actual code/test seams. | Adapter and predicate guides, issue forms, PR checklist, versioning and support policy, one complete `mise run ci`. | A new scientific predicate still needs an independent human/source review. |
| OpenMM maintainer | Decide whether the old Context patch is worth revisiting. | One reconstructed incident, no Context overhead measurement, unclear external-vs-upstream position. | Exact base/head Context benchmark, public receipt, placement decision, stop criteria, #3856 coverage counterexample. | The measured implementation is too costly; no upstream message should be sent for it. |
| First-time technical evaluator | Understand a demo without knowing constraint-solver vocabulary. | A zero-coverage pass looked green; stored reports competed with live demos; terms were undefined. | Neutral “No applicable checks,” glossary, stored references under advanced disclosure, clearer export names and help links. | The interface remains technical research software, not a general simulation tutorial. |
| Privacy/security reviewer | Verify that unpublished input stays local and automation fails closed. | Browser no-egress existed, but there was no equivalent distributable CLI boundary. | Browser no-egress E2E, no accounts/backend, offline read-only container smoke, non-root user, read-only inputs, separate outputs. | GitHub artifacts and public issue uploads remain external storage; the browser CSP still has documented 3Dmol/theme compatibility exceptions. |

## Release readiness rule

The source is ready for a release tag only when all six first tasks pass from a clean checkout and
every known boundary above remains visible. The release is ready to announce only after the tag
workflow publishes the exact OCI image, that tag is anonymously pullable, and the deployed browser
comes from the same tagged tree. A green build alone is insufficient.
