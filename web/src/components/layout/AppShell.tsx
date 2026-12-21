import { AuthGate } from "@/components/auth/AuthGate";
import { HeaderBar } from "./HeaderBar";
import { WakeUpBanner } from "./WakeUpBanner";

/**
 * The header stays put; the page scrolls under it (in <main>). A page can
 * fill exactly the space left and scroll only part of itself (the chat does)
 * by putting the "fill-screen" class on its root ("fill-screen-lg": on
 * computers only).
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-dvh flex-col">
      <header className="shrink-0 bg-white shadow-[0_1px_0_var(--color-stone-200)]">
        <HeaderBar />
      </header>
      <WakeUpBanner />
      <main className="flex min-h-0 flex-1 flex-col overflow-y-auto">
        <div className="mx-auto flex w-full max-w-7xl flex-1 flex-col px-4 py-5 sm:px-8 sm:py-6 has-[.fill-screen]:min-h-0 lg:has-[.fill-screen-lg]:min-h-0">
          <AuthGate>{children}</AuthGate>
        </div>
      </main>
    </div>
  );
}
