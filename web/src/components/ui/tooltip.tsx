import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { cn } from "@/lib/cn";

export const TooltipProvider = TooltipPrimitive.Provider;
export const Tooltip = TooltipPrimitive.Root;
export const TooltipTrigger = TooltipPrimitive.Trigger;

export function TooltipContent({
  className,
  sideOffset = 6,
  ...props
}: React.ComponentProps<typeof TooltipPrimitive.Content>) {
  return (
    <TooltipPrimitive.Portal>
      <TooltipPrimitive.Content
        sideOffset={sideOffset}
        className={cn(
          "z-50 max-w-xs rounded-sm border border-border-strong bg-panel-raised px-2.5 py-1.5 text-[12px] leading-snug text-ink shadow-panel",
          "data-[state=delayed-open]:cg-rise",
          className,
        )}
        {...props}
      />
    </TooltipPrimitive.Portal>
  );
}
