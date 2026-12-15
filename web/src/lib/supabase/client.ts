// The browser's Supabase client, used only for sign-in. The publishable key
// is meant to be public; what protects data is the backend checking tokens.
import { type SupabaseClient, createClient } from "@supabase/supabase-js";

const URL = process.env.NEXT_PUBLIC_SUPABASE_URL;
const KEY = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

/** Without Supabase settings the app runs in dev mode: no sign-in, matching
 *  the backend's AUTH_MODE=dev. */
export const authEnabled = Boolean(URL && KEY);

let client: SupabaseClient | null = null;

export function getSupabase(): SupabaseClient {
  if (!authEnabled) throw new Error("Supabase sign-in is not configured");
  // PKCE: the magic link carries a one-time code that only this browser can
  // exchange (it holds the matching secret), so a leaked link is useless.
  client ??= createClient(URL!, KEY!, { auth: { flowType: "pkce", persistSession: true } });
  return client;
}
