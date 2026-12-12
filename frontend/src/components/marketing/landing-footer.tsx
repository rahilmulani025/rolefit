import Link from "next/link";
import { BrandMark } from "@/components/brand-mark";
import { BackendStatusIndicator } from "@/features/system/backend-status";

export function LandingFooter() {
  return (
    <footer className="border-t border-line bg-surface">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-4">
          <div className="md:col-span-2">
            <BrandMark href="/" showTagline />
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-muted">
              Career preparation for students, fresh graduates, and job seekers. RoleFit helps you
              present your genuine experience clearly without fabricating qualifications.
            </p>
          </div>

          <div>
            <h2 className="text-xs font-semibold tracking-wide text-navy uppercase">Product</h2>
            <ul className="mt-3 space-y-2 text-sm text-muted">
              <li>
                <a href="#how-it-works" className="hover:text-navy">
                  How it works
                </a>
              </li>
              <li>
                <a href="#features" className="hover:text-navy">
                  Features
                </a>
              </li>
              <li>
                <Link href="/analysis/new" className="hover:text-navy">
                  New job analysis
                </Link>
              </li>
              <li>
                <Link href="/resumes" className="hover:text-navy">
                  Resume workspace
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h2 className="text-xs font-semibold tracking-wide text-navy uppercase">Account</h2>
            <ul className="mt-3 space-y-2 text-sm text-muted">
              <li>
                <Link href="/login" className="hover:text-navy">
                  Sign in
                </Link>
              </li>
              <li>
                <Link href="/signup" className="hover:text-navy">
                  Get started
                </Link>
              </li>
              <li>
                <Link href="/dashboard" className="hover:text-navy">
                  Career workspace
                </Link>
              </li>
            </ul>
          </div>
        </div>

        {process.env.NODE_ENV === "development" && <BackendStatusIndicator />}

        <div className="mt-8 flex flex-col items-start justify-between gap-2 border-t border-line pt-6 text-xs text-muted sm:flex-row sm:items-center">
          <p>© {new Date().getFullYear()} RoleFit. Built for candidates.</p>
          <p>Evidence-grounded guidance · No fabricated credentials</p>
        </div>
      </div>
    </footer>
  );
}
