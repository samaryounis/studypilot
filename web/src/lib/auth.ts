// Connects sign-in to the API client: every request carries the current
// access token, and a 401 signs the browser out (which sends it to /login).
import { configureAuth } from "./api/client";
import { authEnabled, getSupabase } from "./supabase/client";

export const MIN_PASSWORD_LENGTH = 8;

export function setUpAuth(): void {
  if (!authEnabled) return;
  const supabase = getSupabase();
  configureAuth({
    // getSession refreshes an expired access token automatically.
    getToken: async () =>
      (await supabase.auth.getSession()).data.session?.access_token ?? null,
    onUnauthorized: () => void supabase.auth.signOut(),
  });
}

export function callbackUrl(): string {
  return `${window.location.origin}/auth/callback`;
}

// The email link opens in a new tab, so "set a password after signing in" is
// remembered in localStorage (shared by the browser's tabs), not in the URL:
// Supabase only redirects to the exact callback URL it allows.
const NEXT_KEY = "studypilot:after-sign-in";

export function rememberSetPassword(storage: Storage = localStorage): void {
  storage.setItem(NEXT_KEY, "/set-password");
}

/** Where to go once the email link signed the user in; forgets the choice. */
export function takeNextAfterSignIn(storage: Storage = localStorage): string {
  const next = storage.getItem(NEXT_KEY);
  storage.removeItem(NEXT_KEY);
  return next === "/set-password" ? next : "/";
}
