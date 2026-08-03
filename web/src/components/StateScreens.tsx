import { FileXIcon, WarningOctagonIcon } from "@phosphor-icons/react";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody } from "@/components/ui/panel";
import { Skeleton } from "@/components/ui/skeleton";

export function LoadingState() {
  return (
    <div className="space-y-6" aria-busy="true" aria-live="polite">
      <span className="sr-only">Running constraint checker…</span>
      <Panel>
        <PanelBody className="space-y-4">
          <div className="flex items-center justify-between">
            <Skeleton className="h-8 w-40" />
            <Skeleton className="h-8 w-56" />
          </div>
          <Skeleton className="h-4 w-72" />
        </PanelBody>
      </Panel>
      <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr]">
        <Skeleton className="h-[420px] w-full rounded-md" />
        <div className="space-y-4">
          <Skeleton className="h-40 w-full rounded-md" />
          <Skeleton className="h-40 w-full rounded-md" />
        </div>
      </div>
    </div>
  );
}

function CenteredState({
  icon,
  title,
  children,
  tone = "neutral",
}: {
  icon: React.ReactNode;
  title: string;
  children: React.ReactNode;
  tone?: "neutral" | "error";
}) {
  return (
    <Panel className="mx-auto max-w-xl">
      <PanelBody className="flex flex-col items-center gap-3 py-12 text-center">
        <span
          className={
            tone === "error"
              ? "flex size-12 items-center justify-center rounded-md border border-sev-error/40 bg-sev-error-soft text-sev-error"
              : "flex size-12 items-center justify-center rounded-md border border-border bg-bg-sunken text-ink-muted"
          }
          aria-hidden
        >
          {icon}
        </span>
        <h2 className="text-lg font-semibold text-ink">{title}</h2>
        <div className="max-w-sm text-[13.5px] leading-relaxed text-ink-muted">{children}</div>
      </PanelBody>
    </Panel>
  );
}

export function InvalidInputState({
  detail,
  filename,
  onBack,
}: {
  detail?: string;
  filename?: string;
  onBack: () => void;
}) {
  return (
    <CenteredState
      icon={<FileXIcon weight="bold" className="size-6" />}
      title="Input could not be loaded"
      tone="error"
    >
      <p>
        {filename ? (
          <>
            <span className="font-mono text-[12px]">{filename}</span> could not be parsed into{" "}
          </>
        ) : (
          "The input could not be parsed into "
        )}
        a validated <span className="font-mono text-[12px]">constraintguard-graph-v0</span>. Nothing
        is analyzed from an unverified graph.
      </p>
      {detail ? (
        <p className="mt-2 rounded-sm border border-border bg-bg-sunken px-2.5 py-1.5 text-left font-mono text-[11.5px] text-sev-error">
          {detail}
        </p>
      ) : null}
      <div className="mt-4">
        <Button variant="outline" onClick={onBack}>
          Back to loader
        </Button>
      </div>
    </CenteredState>
  );
}

export function WorkerErrorState({ detail, onRetry }: { detail?: string; onRetry: () => void }) {
  return (
    <CenteredState
      icon={<WarningOctagonIcon weight="bold" className="size-6" />}
      title="Checker worker failed"
      tone="error"
    >
      <p>
        The bundled checker failed before returning a result. No stored result was substituted.
        Return to the loader and retry the local checker.
      </p>
      {detail ? (
        <p className="mt-2 rounded-sm border border-border bg-bg-sunken px-2.5 py-1.5 text-left font-mono text-[11.5px] text-sev-error">
          {detail}
        </p>
      ) : null}
      <div className="mt-4">
        <Button variant="outline" onClick={onRetry}>
          Re-run checker
        </Button>
      </div>
    </CenteredState>
  );
}
