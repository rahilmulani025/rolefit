import Link from "next/link";
import type { ReactNode } from "react";
import { BrandMark } from "@/components/brand-mark";

export function AuthShell({
  title,
  description,
  children,
  footerText,
  footerLinkHref,
  footerLinkLabel,
}: {
  title: string;
  description: string;
  children: ReactNode;
  footerText: string;
  footerLinkHref: string;
  footerLinkLabel: string;
}) {
  return (
    <div className="flex min-h-dvh flex-col justify-between bg-canvas px-4 py-8 sm:px-6">
      <header className="mx-auto flex w-full max-w-md items-center justify-between">
        <BrandMark href="/" />
        <Link href="/" className="text-xs font-medium text-muted hover:text-navy">
          Back to home
        </Link>
      </header>

      <main className="mx-auto my-8 w-full max-w-md">
        <div className="rounded-xl border border-line border-t-4 border-t-teal bg-surface p-6 shadow-sm sm:p-8">
          <div className="mb-6">
            <h1 className="text-2xl font-semibold tracking-tight text-navy">{title}</h1>
            <p className="mt-1.5 text-sm leading-relaxed text-muted">{description}</p>
          </div>
          {children}
        </div>

        <p className="mt-5 text-center text-sm text-muted">
          {footerText}{" "}
          <Link href={footerLinkHref} className="font-semibold text-navy hover:underline">
            {footerLinkLabel}
          </Link>
        </p>
      </main>

      <footer className="mx-auto w-full max-w-md text-center text-xs text-muted">
        RoleFit · Align. Optimize. Prepare.
      </footer>
    </div>
  );
}
