import { cn } from "@/lib/cn";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn("animate-pulse rounded-md bg-surface-subtle", className)}
    />
  );
}

export function SkeletonCard() {
  return (
    <div
      aria-hidden="true"
      className="rounded-xl border border-line bg-surface p-5 shadow-xs sm:p-6"
    >
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="mt-3 h-7 w-1/2" />
      <Skeleton className="mt-4 h-3 w-full" />
      <Skeleton className="mt-2 h-3 w-4/5" />
    </div>
  );
}
