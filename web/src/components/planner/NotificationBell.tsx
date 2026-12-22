"use client";

import { useRouter } from "next/navigation";
import { useCallback, useRef, useState } from "react";
import { useDismiss } from "@/hooks/useDismiss";
import {
  useNotificationCount,
  useNotifications,
  useReadAllNotifications,
  useReadNotification,
} from "@/hooks/usePlanner";
import type { AppNotification } from "@/lib/api/types";
import { cn } from "@/lib/cn";

const ago = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

function timeAgo(iso: string): string {
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60_000);
  if (minutes < 60) return ago.format(-minutes, "minute");
  if (minutes < 1440) return ago.format(-Math.round(minutes / 60), "hour");
  return ago.format(-Math.round(minutes / 1440), "day");
}

/** 🔔 in the header: reminders that came due, newest first. */
export function NotificationBell() {
  const count = useNotificationCount();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const list = useNotifications(open);
  const readOne = useReadNotification();
  const readAll = useReadAllNotifications();
  const router = useRouter();
  useDismiss(
    box,
    open,
    useCallback(() => setOpen(false), []),
  );
  const unread = count.data?.unread ?? 0;

  function openItem(n: AppNotification) {
    if (!n.read) readOne.mutate(n.id);
    setOpen(false);
    if (n.link) router.push(n.link);
  }

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label={unread ? `Notifications, ${unread} new` : "Notifications"}
        className="relative grid size-9 place-items-center rounded-full bg-stone-100 text-stone-700 hover:bg-stone-200"
      >
        <svg
          viewBox="0 0 24 24"
          className="size-5"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path
            d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"
            strokeLinejoin="round"
          />
          <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" strokeLinecap="round" />
        </svg>
        {unread > 0 && (
          <span className="absolute -end-1 -top-1 min-w-5 rounded-full bg-red-600 px-1 text-center text-[11px] font-bold leading-5 text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute end-0 top-full z-30 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-[18px] bg-white p-2 shadow-[0_12px_40px_rgb(20_33_61/0.16)] ring-1 ring-stone-200">
          <div className="flex items-center justify-between px-2 py-1.5">
            <p className="text-sm font-extrabold">Notifications</p>
            {unread > 0 && (
              <button
                type="button"
                onClick={() => readAll.mutate()}
                className="text-xs font-bold text-brand-700 hover:underline"
              >
                Mark all as read
              </button>
            )}
          </div>
          {list.isPending ? (
            <p className="px-2 py-3 text-sm text-stone-500">Loading…</p>
          ) : !list.data?.length ? (
            <p className="px-2 py-3 text-sm text-stone-600">
              Nothing yet. Reminders you set on events and tasks show up here.
            </p>
          ) : (
            <ul className="max-h-96 overflow-y-auto">
              {list.data.map((n) => (
                <li key={n.id}>
                  <button
                    type="button"
                    onClick={() => openItem(n)}
                    className={cn(
                      "flex w-full gap-2.5 rounded-xl px-2 py-2 text-start hover:bg-stone-50",
                      !n.read && "bg-brand-50/60",
                    )}
                  >
                    <span
                      aria-hidden
                      className={cn(
                        "mt-1.5 size-2 shrink-0 rounded-full",
                        n.read ? "bg-transparent" : "bg-brand-600",
                      )}
                    />
                    <span className="min-w-0 flex-1">
                      <span
                        className={cn(
                          "block text-sm text-ink",
                          !n.read && "font-bold",
                        )}
                        dir="auto"
                      >
                        {n.title}
                      </span>
                      {n.body && (
                        <span className="block text-xs text-stone-600">
                          {n.body}
                        </span>
                      )}
                      <span className="block text-[11px] text-stone-400">
                        {timeAgo(n.created_at)}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
