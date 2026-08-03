import { useEffect, useRef, useState } from "react";
import type { Atom, Constraint } from "@/lib/diagnostic-schema";

/*
  MoleculeViewer renders the constraint graph as a real WebGL molecular scene
  via 3Dmol.js. It is loaded lazily (React.lazy in the parent) so the ~heavy
  WebGL bundle only downloads when a diagnostic is on screen. The bad cluster —
  atoms and constraints named by the selected finding — is emphasised with the
  accent color, thicker bonds, and a wireframe cage; everything else is muted,
  so the failure is legible at a glance. Positions are nm; we scale to Angstrom
  spacing for a comfortable default zoom.
*/

const SCALE = 10; // nm -> visual units

function readDocumentTheme(): "light" | "dark" {
  return document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
}

// Instrument palette, resolved from CSS variables so the scene matches theme.
function readColor(varName: string, fallback: string): string {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
  if (!raw) return fallback;
  const context = document.createElement("canvas").getContext("2d");
  if (!context) return fallback;
  context.fillStyle = fallback;
  context.fillStyle = `hsl(${raw})`;
  return context.fillStyle;
}

export interface MoleculeViewerProps {
  atoms: Atom[];
  constraints: Constraint[];
  highlightAtomIds: number[];
  highlightConstraintIds: string[];
  reducedMotion: boolean;
}

export default function MoleculeViewer({
  atoms,
  constraints,
  highlightAtomIds,
  highlightConstraintIds,
  reducedMotion,
}: MoleculeViewerProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [theme, setTheme] = useState(readDocumentTheme);

  useEffect(() => {
    const root = document.documentElement;
    const observer = new MutationObserver(() => setTheme(readDocumentTheme()));
    observer.observe(root, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    let disposed = false;
    const host = hostRef.current;
    const initializedTheme = theme;
    // biome-ignore lint/suspicious/noExplicitAny: 3Dmol has no first-class ESM types
    let viewer: any = null;
    setFailed(null);

    (async () => {
      try {
        // Fail fast to the readable fallback when the environment has no WebGL
        // context (3Dmol would otherwise render a silent black canvas).
        const probe = document.createElement("canvas");
        const gl = probe.getContext("webgl2") ?? probe.getContext("webgl");
        if (!gl) throw new Error("no WebGL context");

        const $3Dmol = await import("3dmol");
        if (disposed || !host || readDocumentTheme() !== initializedTheme) return;

        const badAtoms = new Set(highlightAtomIds);
        const badConstraints = new Set(highlightConstraintIds);
        const byId = new Map(atoms.map((a) => [a.id, a]));

        const accent = readColor("--accent", "#3bb4c4");
        const errorC = readColor("--sev-error", "#d64541");
        const muted = readColor("--ink-faint", "#8a8f99");
        const bg = readColor("--bg-sunken", "#101418");

        host.replaceChildren();
        viewer = $3Dmol.createViewer(host, { backgroundColor: bg });

        for (const atom of atoms) {
          const bad = badAtoms.has(atom.id);
          viewer.addSphere({
            center: {
              x: atom.position[0] * SCALE,
              y: atom.position[1] * SCALE,
              z: atom.position[2] * SCALE,
            },
            radius: bad ? 0.5 : 0.34,
            color: bad ? errorC : muted,
            opacity: bad ? 1 : 0.55,
          });
          viewer.addLabel(atom.label ?? String(atom.id), {
            position: {
              x: atom.position[0] * SCALE,
              y: atom.position[1] * SCALE,
              z: atom.position[2] * SCALE,
            },
            fontSize: 11,
            fontColor: bad ? errorC : muted,
            backgroundColor: bg,
            backgroundOpacity: 0.6,
            inFront: true,
          });
        }

        for (const c of constraints) {
          const a = byId.get(c.atom_ids[0]);
          const b = byId.get(c.atom_ids[1]);
          if (!a || !b) continue;
          const bad = badConstraints.has(c.id);
          viewer.addCylinder({
            start: { x: a.position[0] * SCALE, y: a.position[1] * SCALE, z: a.position[2] * SCALE },
            end: { x: b.position[0] * SCALE, y: b.position[1] * SCALE, z: b.position[2] * SCALE },
            radius: bad ? 0.12 : 0.06,
            color: bad ? accent : muted,
            opacity: bad ? 0.95 : 0.4,
            dashed: bad,
            fromCap: 1,
            toCap: 1,
          });
        }

        viewer.zoomTo();
        viewer.render();
        if (!reducedMotion) viewer.spin("y", 0.35);
      } catch (err) {
        if (!disposed) setFailed(err instanceof Error ? err.message : "WebGL unavailable");
      }
    })();

    return () => {
      disposed = true;
      try {
        viewer?.spin?.(false);
        viewer?.clear?.();
        host?.replaceChildren();
      } catch {
        // viewer may not have initialised
      }
    };
  }, [atoms, constraints, highlightAtomIds, highlightConstraintIds, reducedMotion, theme]);

  const summary = `3D model: ${atoms.length} atoms, ${constraints.length} constraints; ${highlightAtomIds.length} atoms in the flagged cluster.`;

  if (failed) {
    return (
      <div
        className="flex h-full min-h-64 flex-col items-center justify-center gap-2 p-6 text-center text-sm text-ink-muted"
        role="img"
        aria-label={`Molecular viewer unavailable. ${summary}`}
      >
        <p className="font-medium text-ink">3D viewer unavailable</p>
        <p className="max-w-sm text-ink-faint">
          WebGL could not start ({failed}). The atoms, constraints and flagged cluster are listed in
          the panels beside this view.
        </p>
      </div>
    );
  }

  return (
    <div className="relative h-full min-h-64 w-full" data-viewer-theme={theme}>
      <div ref={hostRef} className="absolute inset-0" role="img" aria-label={summary} />
    </div>
  );
}
