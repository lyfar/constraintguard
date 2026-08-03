import { forwardRef } from "react";
import { cn } from "@/lib/cn";

/*
  Panel — the instrument's base surface. Replaces shadcn's rounded "Card":
  tight radius, a hairline border, a faint top highlight so panels read as
  physical plates on the grid rather than floating cards.
*/
export const Panel = forwardRef<HTMLDivElement, React.HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => (
    <div
      ref={ref}
      className={cn(
        "relative rounded-md border border-border bg-panel shadow-panel",
        "before:pointer-events-none before:absolute before:inset-x-0 before:top-0 before:h-px before:bg-white/5",
        className,
      )}
      {...props}
    />
  ),
);
Panel.displayName = "Panel";

export function PanelHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "flex items-center justify-between gap-3 border-b border-border px-4 py-2.5",
        className,
      )}
      {...props}
    />
  );
}

export function PanelTitle({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h2
      className={cn(
        "text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint",
        className,
      )}
      {...props}
    >
      {children}
    </h2>
  );
}

export function PanelBody({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("p-4", className)} {...props} />;
}
