import type { Session } from "@supabase/supabase-js";
import { useEffect, useState } from "react";
import { authEnabled, getSupabase } from "@/lib/supabase/client";

type State = { session: Session | null; loading: boolean };

/** The current sign-in, kept up to date. In dev mode: never loading, no session. */
export function useSession(): State {
  const [state, setState] = useState<State>({ session: null, loading: authEnabled });

  useEffect(() => {
    if (!authEnabled) return;
    const supabase = getSupabase();
    let alive = true;
    void supabase.auth.getSession().then(({ data }) => {
      if (alive) setState({ session: data.session, loading: false });
    });
    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      if (alive) setState({ session, loading: false });
    });
    return () => {
      alive = false;
      data.subscription.unsubscribe();
    };
  }, []);

  return state;
}
