import {
  CheckCircleIcon,
  ProhibitIcon,
  UploadSimpleIcon,
  WarningDiamondIcon,
} from "@phosphor-icons/react";
import { useId, useRef } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/cn";
import type { DemoKind } from "@/lib/fixtures";
import { DEMO_FIXTURES } from "@/lib/fixtures";

const KIND_ICON: Record<DemoKind, typeof CheckCircleIcon> = {
  valid: CheckCircleIcon,
  degenerate: WarningDiamondIcon,
  impossible: ProhibitIcon,
};

const KIND_FG: Record<DemoKind, string> = {
  valid: "text-sev-ok",
  degenerate: "text-sev-warning",
  impossible: "text-sev-error",
};

export function DemoSelector({
  activeId,
  onSelect,
  onSelectReference,
  layout = "grid",
}: {
  activeId?: string;
  onSelect: (id: string) => void;
  onSelectReference?: (id: string) => void;
  layout?: "grid" | "row";
}) {
  return (
    <div className="w-full space-y-2">
      <div
        className={cn(
          layout === "grid" ? "grid gap-3 sm:grid-cols-3" : "flex flex-wrap gap-2",
          "w-full",
        )}
      >
        {DEMO_FIXTURES.map((demo) => {
          const Icon = KIND_ICON[demo.kind];
          const active = demo.id === activeId;
          return (
            <button
              key={demo.id}
              type="button"
              onClick={() => onSelect(demo.id)}
              aria-pressed={active}
              className={cn(
                "group flex flex-col gap-1.5 rounded-md border p-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                active
                  ? "border-accent/70 bg-accent-soft/40 ring-1 ring-accent/30"
                  : "border-border bg-panel hover:border-border-strong",
                layout === "row" && "flex-1",
              )}
            >
              <span className="flex items-center gap-2">
                <Icon weight="bold" className={cn("size-4", KIND_FG[demo.kind])} aria-hidden />
                <span className="font-medium text-ink">{demo.label}</span>
              </span>
              {layout === "grid" && (
                <span className="text-[12.5px] leading-snug text-ink-muted">{demo.blurb}</span>
              )}
            </button>
          );
        })}
      </div>
      {onSelectReference && layout === "grid" && (
        <details className="text-[11px] text-ink-faint">
          <summary className="w-fit cursor-pointer underline decoration-border-strong underline-offset-2 hover:text-ink">
            Fixture reference data (advanced)
          </summary>
          <p className="mt-1">Stored reports are comparison data, not a live check.</p>
          <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
            {DEMO_FIXTURES.map((demo) => (
              <button
                key={demo.id}
                type="button"
                className="underline decoration-border-strong underline-offset-2 hover:text-ink"
                onClick={() => onSelectReference(demo.id)}
              >
                Stored result: {demo.label}
              </button>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

export function FileButton({
  onFile,
  variant = "outline",
  children,
}: {
  onFile: (file: File) => void;
  variant?: "accent" | "outline" | "subtle";
  children?: React.ReactNode;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const inputId = useId();
  return (
    <>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept="application/json,.json"
        aria-label="Load constraint graph JSON file"
        className="sr-only"
        tabIndex={-1}
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onFile(file);
          e.target.value = "";
        }}
      />
      <Button variant={variant} onClick={() => inputRef.current?.click()}>
        <UploadSimpleIcon weight="bold" className="size-4" aria-hidden />
        {children ?? "Load graph JSON"}
      </Button>
    </>
  );
}

export function OpenMMFileButton({
  onFiles,
  variant = "outline",
}: {
  onFiles: (files: File[]) => void;
  variant?: "accent" | "outline" | "subtle";
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const inputId = useId();
  return (
    <>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept=".xml,.pdb,.ent,application/xml,text/xml,chemical/x-pdb"
        multiple
        aria-label="Load OpenMM System XML and optional PDB files"
        className="sr-only"
        tabIndex={-1}
        onChange={(event) => {
          const files = Array.from(event.target.files ?? []);
          if (files.length > 0) onFiles(files);
          event.target.value = "";
        }}
      />
      <Button variant={variant} onClick={() => inputRef.current?.click()}>
        <UploadSimpleIcon weight="bold" className="size-4" aria-hidden />
        OpenMM System XML (+ optional PDB)
      </Button>
    </>
  );
}

export function LammpsFileButton({
  onFile,
  variant = "outline",
}: {
  onFile: (file: File) => void;
  variant?: "accent" | "outline" | "subtle";
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const inputId = useId();
  return (
    <>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept="application/json,.json"
        aria-label="Load bounded LAMMPS constraint fixture"
        className="sr-only"
        tabIndex={-1}
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onFile(file);
          event.target.value = "";
        }}
      />
      <Button variant={variant} onClick={() => inputRef.current?.click()}>
        <UploadSimpleIcon weight="bold" className="size-4" aria-hidden />
        LAMMPS fixture
      </Button>
    </>
  );
}
