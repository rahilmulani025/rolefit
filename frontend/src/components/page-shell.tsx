import type { ReactNode } from "react";

export function PageShell({ children }: { children: ReactNode }) {
  return (
    <main className="flex min-h-dvh items-center justify-center px-5 py-12 sm:px-8">
      <div className="w-full max-w-xl rounded-2xl border border-line border-t-4 border-t-teal bg-white p-7 shadow-sm sm:p-11">
        {children}
      </div>
    </main>
  );
}
