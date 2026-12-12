import Link from "next/link";
import { cn } from "@/lib/cn";

type BrandMarkProps = {
  href?: string;
  showTagline?: boolean;
  size?: "sm" | "md" | "lg";
  className?: string;
};

/**
 * Temporary RoleFit text wordmark until final logo assets are placed in
 * `frontend/public/brand/`.
 */
export function BrandMark({
  href = "/",
  showTagline = false,
  size = "md",
  className,
}: BrandMarkProps) {
  const sizeClasses = {
    sm: "text-lg",
    md: "text-xl",
    lg: "text-2xl",
  }[size];

  const content = (
    <span className={cn("inline-flex items-baseline gap-2.5", className)}>
      <span className={cn("font-semibold tracking-tight text-navy", sizeClasses)}>
        Role<span className="text-teal">Fit</span>
      </span>
      {showTagline && (
        <span className="hidden text-xs font-medium tracking-wide text-muted sm:inline">
          Align. Optimize. Prepare.
        </span>
      )}
    </span>
  );

  if (!href) {
    return content;
  }

  return (
    <Link
      href={href}
      className="inline-flex items-center rounded-md focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-navy"
      aria-label="RoleFit home"
    >
      {content}
    </Link>
  );
}
