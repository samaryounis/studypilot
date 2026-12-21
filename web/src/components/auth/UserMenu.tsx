"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useMe } from "@/hooks/useAdmin";
import { useSession } from "@/hooks/useSession";
import { authEnabled, getSupabase } from "@/lib/supabase/client";

/** The round initial in the header; opens to the account links. */
export function UserMenu() {
  const { session } = useSession();
  const me = useMe();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !box.current?.contains(e.target as Node))
        setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  const email = session?.user.email ?? me.data?.email ?? "";
  const name = me.data?.display_name || email;
  const initial = (name.trim()[0] ?? "?").toUpperCase();
  const item = "block w-full rounded-xl px-3 py-2 text-start text-sm font-semibold hover:bg-stone-50";

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label="Account"
        className="grid size-9 place-items-center rounded-full bg-ink text-sm font-bold text-white hover:bg-ink-soft"
      >
        {initial}
      </button>
      {open && (
        <div className="absolute end-0 top-full z-30 mt-2 w-60 rounded-[18px] bg-white p-2 shadow-[0_12px_40px_rgb(20_33_61/0.16)] ring-1 ring-stone-200">
          {email && <p className="truncate px-3 pb-2 pt-1 text-xs text-stone-500">{email}</p>}
          <div onClick={() => setOpen(false)}>
            {me.data?.is_admin && (
              <Link href="/admin" className={item}>
                Admin
              </Link>
            )}
            {authEnabled && session && (
              <>
                <Link href="/set-password" className={item}>
                  Change password
                </Link>
                <button
                  type="button"
                  onClick={() => void getSupabase().auth.signOut()}
                  className={`${item} text-brand-800`}
                >
                  Sign out
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
