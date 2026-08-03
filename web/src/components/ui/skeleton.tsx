import { cn } from "@/lib/cn";

export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-sm bg-bg-sunken/80 motion-reduce:animate-none",
        className,
      )}
      {...props}
    />
  );
}
