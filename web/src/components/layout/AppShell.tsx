import Link from "next/link";
import { AuthGate } from "@/components/auth/AuthGate";
import { UserMenu } from "@/components/auth/UserMenu";
import { WakeUpBanner } from "./WakeUpBanner";

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh">
      <header className="border-b border-stone-200 bg-white">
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
      <main className="mx-auto max-w-5xl px-4 py-6 sm:px-6 sm:py-8">
        <AuthGate>{children}</AuthGate>
      </main>
    </div>
  );
}
