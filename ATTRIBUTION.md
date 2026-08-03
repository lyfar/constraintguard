# Attribution

## Browser runtime

The static web application uses these direct third-party packages from the
locked production dependency graph:

| Package | Locked version | License | Project |
| --- | ---: | --- | --- |
| 3Dmol.js | 2.5.5 | BSD-3-Clause | <https://3dmol.org> |
| IBM Plex Sans | 5.3.0 | OFL-1.1 | <https://fontsource.org/fonts/ibm-plex-sans> |
| IBM Plex Mono | 5.3.0 | OFL-1.1 | <https://fontsource.org/fonts/ibm-plex-mono> |
| Phosphor Icons for React | 2.1.10 | MIT | <https://phosphoricons.com> |
| Radix UI Separator, Tabs, and Tooltip | 1.1.15 / 1.1.21 / 1.2.16 | MIT | <https://www.radix-ui.com/primitives> |
| class-variance-authority | 0.7.1 | Apache-2.0 | <https://cva.style> |
| clsx | 2.1.1 | MIT | <https://github.com/lukeed/clsx> |
| React and React DOM | 19.2.8 | MIT | <https://react.dev> |
| tailwind-merge | 3.6.0 | MIT | <https://github.com/dcastil/tailwind-merge> |
| Zod | 4.4.3 | MIT | <https://zod.dev> |

`@constraintguard/wasm` is built from this repository and uses Apache-2.0.
`web/scripts/bun-dependency-inventory.ts` derives the full direct and transitive
production inventory from `web/bun.lock` for release receipts.

3Dmol.js incorporates GLmol, Three.js, and jQuery code. IBM owns the IBM Plex
font software. Required copyright and license notices appear in
`THIRD_PARTY_NOTICES.md`.

## Scientific fixtures

ConstraintGuard authors the committed fixture files and dedicates them under
CC0-1.0. The issue 3603 XML and PDB re-express numeric test parameters credited
to Justin MacCallum's public OpenMM issue. The issue contains no attachments or
per-post license statement, and this repository does not reproduce its prose or
Python source. `fixtures/PROVENANCE.md` records the source identifiers,
transformation, checksums, and license boundary.

The public corpus manifest contains RCSB identifiers, source URLs, and hashes.
It does not vendor RCSB structures. RCSB terms and the pinned preparation recipe
appear in the manifest and `fixtures/PROVENANCE.md`.
