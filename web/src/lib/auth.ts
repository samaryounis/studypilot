// Connects sign-in to the API client: every request carries the current
// access token, and a 401 signs the browser out (which sends it to /login).
import { configureAuth } from "./api/client";
import { authEnabled, getSupabase } from "./supabase/client";

export function setUpAuth(): void {
  if (!authEnabled) return;
  const supabase = getSupabase();
  configureAuth({
    // getSession refreshes an expired access token automatically.
    getToken: async () => (await supabase.auth.getSession()).data.session?.access_token ?? null,
    onUnauthorized: () => void supabase.auth.signOut(),
  });
}

export function callbackUrl(): string {
  return `${window.location.origin}/auth/callback`;
}
