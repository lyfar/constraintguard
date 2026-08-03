# ADR 0002: static local architecture

Date: 2026-08-04
Status: accepted

## Context

The Vite application can parse supported files and execute the Rust core through
WASM in a Web Worker. The CLI can process the same scientific contracts on the
local machine. Neither path needs a project server.

Molecular inputs may contain unpublished structures or research details. The
simplest useful privacy boundary keeps those inputs inside the selected local
runtime.

## Decision

Ship two execution surfaces:

```text
browser file -> browser memory -> Web Worker -> WASM -> download

local file -> Python adapter -> native Rust core -> local report
```

Host `web/dist` as static assets. Do not add an application API, user database,
or implicit synchronization. The browser may request its own versioned assets.
It must not send filenames, molecular source bytes, normalized graphs,
coordinates, hashes, or findings.

Exports require a user action and remain local downloads. Future multi-run
organization, if needed, starts as an exportable local file format.

## Consequences

- The browser works after its assets load without an application service.
- Static hosting logs may record normal asset requests, but scientific inputs
  do not enter those requests.
- Browser no-egress tests inspect request traffic and storage for the built
  artifact.
- The CLI remains usable without the web application.
- A future network feature requires a new ADR and a separate, visible consent
  boundary.
