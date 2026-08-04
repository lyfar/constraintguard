import { CrosshairSimpleIcon } from "@phosphor-icons/react";
import type { ReactNode } from "react";
import { ThemeToggle } from "@/components/ThemeToggle";

export function DiagnosticHeader({ right }: { right?: ReactNode }) {
  return (
    <header className="sticky top-0 z-20 border-b border-border bg-bg/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1400px] items-center justify-between gap-4 px-4 py-2.5 sm:px-6">
        <div className="flex items-center gap-3">
          <span
            className="flex size-8 items-center justify-center rounded-sm border border-accent/40 bg-accent-soft text-accent-ink"
            aria-hidden
          >
            <CrosshairSimpleIcon weight="bold" className="size-4.5" />
          </span>
          <div className="leading-tight">
            <p className="font-semibold tracking-tight text-ink">ConstraintGuard</p>
            <p className="font-mono text-[11px] text-ink-faint">exact triangle preflight · v0</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {right}
          <a
            className="rounded-xs px-2 py-1 text-[12px] text-ink-muted underline decoration-border-strong underline-offset-2 hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            href="https://github.com/lyfar/constraintguard/blob/v0.2.3/docs/openmm-five-minutes.md"
          >
            Help
          </a>
          <span className="hidden font-mono text-[11px] text-ink-faint md:inline">
            local processing · open-source alpha
          </span>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
