"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { BrandMark } from "@/components/brand-mark";
import { buttonClassName } from "@/components/ui/button";

export function LandingHeader() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    if (!mobileMenuOpen) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setMobileMenuOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileMenuOpen]);

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface/95 backdrop-blur-xs">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <BrandMark href="/" />

        <nav aria-label="Primary navigation" className="hidden items-center gap-7 md:flex">
          <a
            href="#how-it-works"
            className="text-sm font-medium text-muted transition-colors hover:text-navy"
          >
            How it works
          </a>
          <a
            href="#features"
            className="text-sm font-medium text-muted transition-colors hover:text-navy"
          >
            Features
          </a>
          <Link
            href="/dashboard"
            className="text-sm font-medium text-muted transition-colors hover:text-navy"
          >
            Workspace
          </Link>
        </nav>

        <div className="hidden items-center gap-2.5 md:flex">
          <Link href="/login" className={buttonClassName({ variant: "ghost", size: "sm" })}>
            Sign in
          </Link>
          <Link href="/signup" className={buttonClassName({ variant: "primary", size: "sm" })}>
            Get started
          </Link>
        </div>

        <button
          type="button"
          aria-expanded={mobileMenuOpen}
          aria-controls="landing-mobile-menu"
          aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
          onClick={() => setMobileMenuOpen((prev) => !prev)}
          className="inline-flex size-10 cursor-pointer items-center justify-center rounded-lg border border-line text-navy hover:bg-surface-subtle md:hidden"
        >
          {mobileMenuOpen ? (
            <X className="size-5" aria-hidden="true" />
          ) : (
            <Menu className="size-5" aria-hidden="true" />
          )}
        </button>
      </div>

      {mobileMenuOpen && (
        <div
          id="landing-mobile-menu"
          className="border-t border-line bg-surface px-4 py-4 md:hidden"
        >
          <nav aria-label="Mobile navigation" className="flex flex-col gap-2">
            <a
              href="#how-it-works"
              onClick={() => setMobileMenuOpen(false)}
              className="rounded-lg px-3 py-2 text-sm font-medium text-ink hover:bg-surface-subtle"
            >
              How it works
            </a>
            <a
              href="#features"
              onClick={() => setMobileMenuOpen(false)}
              className="rounded-lg px-3 py-2 text-sm font-medium text-ink hover:bg-surface-subtle"
            >
              Features
            </a>
            <Link
              href="/dashboard"
              onClick={() => setMobileMenuOpen(false)}
              className="rounded-lg px-3 py-2 text-sm font-medium text-ink hover:bg-surface-subtle"
            >
              Workspace
            </Link>
            <div className="mt-2 grid grid-cols-2 gap-2.5 border-t border-line pt-3">
              <Link
                href="/login"
                onClick={() => setMobileMenuOpen(false)}
                className={buttonClassName({ variant: "outline", size: "md", className: "w-full" })}
              >
                Sign in
              </Link>
              <Link
                href="/signup"
                onClick={() => setMobileMenuOpen(false)}
                className={buttonClassName({ variant: "primary", size: "md", className: "w-full" })}
              >
                Get started
              </Link>
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
