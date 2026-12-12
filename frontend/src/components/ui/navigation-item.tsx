import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export function NavigationItem({
  href,
  label,
  icon,
  active = false,
  badge,
  onClick,
  className,
}: {
  href: string;
  label: string;
  icon?: ReactNode;
  active?: boolean;
  badge?: string;
  onClick?: () => void;
  className?: string;
}) {
  return (
    <Link
      href={href}
      onClick={onClick}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex items-center justify-between gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
        active
          ? "bg-navy text-white"
          : "text-muted hover:bg-surface-subtle hover:text-navy",
        className,
      )}
    >
      <span className="flex min-w-0 items-center gap-2.5">
        {icon && (
          <span
            aria-hidden="true"
            className={cn("shrink-0", active ? "text-teal-soft" : "text-muted")}
          >
            {icon}
          </span>
        )}
        <span className="truncate">{label}</span>
      </span>
      {badge && (
        <span
          className={cn(
            "shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold tracking-wide uppercase",
            active ? "bg-white/15 text-white" : "bg-surface-subtle text-muted",
          )}
        >
          {badge}
        </span>
      )}
    </Link>
  );
}
