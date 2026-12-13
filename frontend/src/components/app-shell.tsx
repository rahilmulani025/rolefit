"use client";

import {
  BarChart3,
  Briefcase,
  FileText,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Plus,
  Settings,
  UserCircle,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { BrandMark } from "@/components/brand-mark";
import { buttonClassName } from "@/components/ui/button";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel,
  DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ErrorState } from "@/components/ui/error-state";
import { NavigationItem } from "@/components/ui/navigation-item";
import { browserAuth } from "@/lib/auth/browser";

type NavItem = {
  href: string;
  label: string;
  icon: typeof LayoutDashboard;
  badge?: string;
};

type NavGroup = {
  heading: string;
  items: NavItem[];
};

const navGroups: NavGroup[] = [
  {
    heading: "Workspace",
    items: [
      { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { href: "/resumes", label: "My Resumes", icon: FileText },
      { href: "/analysis", label: "Job Analysis", icon: Briefcase },
    ],
  },
  {
    heading: "Preparation",
    items: [
      { href: "/builder", label: "Resume Builder", icon: Layers },
      { href: "/interviews", label: "Mock Interviews", icon: MessageSquareText },
      { href: "/performance", label: "Performance", icon: BarChart3 },
    ],
  },
  {
    heading: "Account",
    items: [{ href: "/settings", label: "Settings", icon: Settings }],
  },
];

function SidebarContent({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="flex h-16 items-center border-b border-line px-5">
          <BrandMark href="/" />
        </div>

        <nav aria-label="Application navigation" className="space-y-6 px-3 py-5">
          {navGroups.map((group) => (
            <div key={group.heading}>
              <p className="mb-2 px-3 text-[11px] font-semibold tracking-wider text-muted uppercase">
                {group.heading}
              </p>
              <ul className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active =
                    pathname === item.href ||
                    (item.href !== "/dashboard" && pathname.startsWith(item.href));
                  return (
                    <li key={item.href}>
                      <NavigationItem
                        href={item.href}
                        label={item.label}
                        icon={<Icon className="size-4" />}
                        active={active}
                        badge={item.badge}
                        onClick={onNavigate}
                      />
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </div>

    </div>
  );
}

export function AppShell({ children, email }: { children: ReactNode; email: string }) {
  const pathname = usePathname();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState(false);

  async function signOut() {
    if (signingOut) return;
    setSigningOut(true);
    setSignOutError(false);
    try {
      const { error } = await browserAuth().auth.signOut({ scope: "local" });
      if (error) throw error;
      window.location.replace("/");
    } catch {
      setSignOutError(true);
      setSigningOut(false);
    }
  }

  useEffect(() => {
    if (!mobileNavOpen) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setMobileNavOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileNavOpen]);

  return (
    <div className="flex min-h-dvh bg-canvas">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-line bg-surface lg:block">
        <div className="sticky top-0 h-dvh overflow-y-auto">
          <SidebarContent pathname={pathname} />
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div
            className="fixed inset-0 bg-navy/35"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <div className="fixed inset-y-0 left-0 w-72 max-w-[85vw] border-r border-line bg-surface shadow-lg">
            <button
              type="button"
              onClick={() => setMobileNavOpen(false)}
              aria-label="Close navigation menu"
              className="absolute top-3.5 right-3 inline-flex size-9 cursor-pointer items-center justify-center rounded-lg text-muted hover:bg-surface-subtle hover:text-navy"
            >
              <X className="size-5" aria-hidden="true" />
            </button>
            <div className="h-full overflow-y-auto">
              <SidebarContent pathname={pathname} onNavigate={() => setMobileNavOpen(false)} />
            </div>
          </div>
        </div>
      )}

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-2 border-b border-line bg-surface/95 px-3 backdrop-blur-xs sm:gap-3 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={mobileNavOpen}
              className="inline-flex size-9 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-line text-navy hover:bg-surface-subtle lg:hidden"
            >
              <Menu className="size-5" aria-hidden="true" />
            </button>
            <div className="shrink-0 lg:hidden">
              <BrandMark href="/" size="sm" />
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
            <Link
              href="/resumes"
              className={buttonClassName({
                variant: "outline",
                size: "sm",
                className: "hidden sm:inline-flex",
              })}
            >
              My Resumes
            </Link>
            <Link
              href="/analysis/new"
              className={buttonClassName({ variant: "primary", size: "sm", className: "px-2.5 sm:px-3" })}
            >
              <Plus className="size-4 shrink-0" aria-hidden="true" />
              <span className="whitespace-nowrap">Analyze</span>
            </Link>
            <DropdownMenu>
              <DropdownMenuTrigger
                aria-label={signingOut ? "Signing out" : "Account menu"}
                disabled={signingOut}
                className={buttonClassName({ variant: "outline", size: "sm" })}
              >
                <UserCircle className="size-4" aria-hidden="true" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="max-w-64">
                <DropdownMenuLabel className="truncate">{email}</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem asChild><Link href="/settings">Settings</Link></DropdownMenuItem>
                <DropdownMenuItem onSelect={() => void signOut()}>
                  <LogOut className="size-4" aria-hidden="true" /> Sign out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
          <div className="mx-auto w-full max-w-5xl">
            {signOutError && <ErrorState className="mb-4" title="Couldn’t sign out" description="Check your connection and try again from the account menu." />}
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
