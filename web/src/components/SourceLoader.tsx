import { FileArrowUpIcon } from "@phosphor-icons/react";
import {
  DemoSelector,
  FileButton,
  LammpsFileButton,
  OpenMMFileButton,
} from "@/components/SourceControls";
import { Panel, PanelBody } from "@/components/ui/panel";

/*
  The empty-state landing: load raw bounded engine input, a normalized graph, or
  a bundled demo. Raw parsing and exact analysis both stay in the local worker.
*/
export function SourceLoader({
  onSelectDemo,
  onSelectReference,
  onFile,
  onOpenMMFiles,
  onLammpsFile,
}: {
  onSelectDemo: (id: string) => void;
  onSelectReference: (id: string) => void;
  onFile: (file: File) => void;
  onOpenMMFiles: (files: File[]) => void;
  onLammpsFile: (file: File) => void;
}) {
  return (
    <Panel className="mx-auto max-w-2xl">
      <PanelBody className="space-y-6 py-8">
        <div className="flex flex-col items-center gap-2 text-center">
          <span
            className="flex size-11 items-center justify-center rounded-md border border-accent/40 bg-accent-soft text-accent-ink"
            aria-hidden
          >
            <FileArrowUpIcon weight="bold" className="size-5" />
          </span>
          <h1 className="text-lg font-semibold text-ink">Preflight molecular constraints</h1>
          <p className="max-w-md text-[13.5px] leading-relaxed text-ink-muted">
            Catch impossible three-atom constraint loops before you create an OpenMM Context. A
            target loop such as 1, 1, 3 cannot exist in Euclidean space and should fail before a
            simulation starts.
          </p>
          <p className="max-w-md text-[12.5px] leading-relaxed text-ink-faint">
            Raw files are parsed and checked in this browser tab. The checker does not upload them,
            create an account, or store a run.
          </p>
        </div>

        <section aria-label="Raw engine inputs" className="space-y-2">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
            Raw engine inputs
          </h2>
          <div className="flex flex-col gap-2 sm:flex-row">
            <OpenMMFileButton onFiles={onOpenMMFiles} variant="accent" />
            <LammpsFileButton onFile={onLammpsFile} />
          </div>
          <p className="text-[13px] font-medium text-ink-muted">
            OpenMM: System XML is required; PDB is optional. A PDB alone is not enough because it
            does not contain the target constraints.
          </p>
          <p className="text-[12px] leading-relaxed text-ink-faint">
            OpenMM: bounded Particles/Constraints XML, optional single-model PDB. LAMMPS: only{" "}
            <span className="font-mono text-[11px]">lammps-constraint-fixture-v0</span>, not general
            input scripts. Limits: XML 64 MiB, PDB 128 MiB, LAMMPS 16 MiB.
          </p>
          <p className="text-[12px] leading-relaxed text-ink-faint">
            Use a PDB exported from the same OpenMM topology with sequential atom serials and
            standard compatible System-mass/PDB-element order. System XML carries no atom
            identities, so this check cannot prove shared topology or provenance. HMR, virtual-site
            and coarse-grained mappings should use XML-only analysis.
          </p>
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-[12px]">
            <a
              className="text-accent-ink underline decoration-accent/50 underline-offset-2"
              href="https://github.com/lyfar/constraintguard/blob/v0.2.0/docs/openmm-five-minutes.md"
            >
              OpenMM in five minutes
            </a>
            <a
              className="text-ink-muted underline decoration-border-strong underline-offset-2"
              href="https://raw.githubusercontent.com/lyfar/constraintguard/v0.2.0/fixtures/openmm/issue-3603.system.xml"
            >
              Example System XML
            </a>
            <a
              className="text-ink-muted underline decoration-border-strong underline-offset-2"
              href="https://raw.githubusercontent.com/lyfar/constraintguard/v0.2.0/fixtures/openmm/issue-3603.pdb"
            >
              Matching example PDB
            </a>
          </div>
        </section>

        <details className="rounded-sm border border-border bg-bg-sunken/50 px-3 py-2 text-[12px] text-ink-muted">
          <summary className="cursor-pointer font-medium text-ink">
            What the two checks mean
          </summary>
          <div className="mt-2 space-y-1.5 leading-relaxed">
            <p>
              A complete triangle has three atoms and all three pair distances constrained. The
              exact check asks whether those three target lengths can coexist.
            </p>
            <p>
              A supported hinge is a four-particle, five-constraint OpenMM pattern. The browser can
              flag the pattern, but the numerical screen requires the local CLI and a pinned OpenMM
              environment.
            </p>
          </div>
        </details>

        <section aria-label="Demo fixtures" className="space-y-2">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
            Demo fixtures
          </h2>
          <DemoSelector onSelect={onSelectDemo} onSelectReference={onSelectReference} />
        </section>

        <section
          aria-label="Load from file"
          className="flex flex-col items-center gap-2 border-t border-border pt-5"
        >
          <FileButton onFile={onFile} />
          <p className="text-[12px] text-ink-faint">
            Advanced: normalized graph JSON · or drag supported files anywhere
          </p>
        </section>
      </PanelBody>
    </Panel>
  );
}
