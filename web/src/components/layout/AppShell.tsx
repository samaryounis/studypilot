import Link from "next/link";
import { AuthGate } from "@/components/auth/AuthGate";
import { UserMenu } from "@/components/auth/UserMenu";
import { WakeUpBanner } from "./WakeUpBanner";

/**
 * The header stays put; the page scrolls under it (in <main>). A page can
 * fill exactly the space left and scroll only part of itself (the chat does)
 * by putting the "fill-screen" class on its root.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-dvh flex-col">
      <header className="shrink-0 border-b border-stone-200 bg-white">
        <div className="mx-auto flex h-14 max-w-5xl items-center px-4 sm:px-6">
          <Link href="/" className="flex items-center gap-2 font-semibold text-stone-900">
            <span className="grid size-7 place-items-center rounded-lg bg-brand-600 text-xs text-white">
              SP
            </span>
            StudyPilot
          </Link>
          <UserMenu />
        </div>
      </header>
      <WakeUpBanner />
      <main className="flex min-h-0 flex-1 flex-col overflow-y-auto">
        <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-4 py-6 sm:px-6 sm:py-8 has-[.fill-screen]:min-h-0">
          <AuthGate>{children}</AuthGate>
        </div>
      </main>
    </div>
  );
}
