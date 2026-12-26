"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { sendHeartbeat } from "@/lib/api/stats";
import type { Streak } from "@/lib/api/types";
import { ActiveTime, BEAT_MS } from "@/lib/heartbeat";
import { keys } from "@/lib/queryKeys";

const INPUTS = [
  "pointerdown",
  "pointermove",
  "keydown",
  "wheel",
  "scroll",
  "touchstart",
];

/**
 * Times active study on this page for the stats and the streak: a heartbeat
 * every 30 seconds while the tab is visible and the student did something in
 * the last 2 minutes. A lost heartbeat is a few seconds, so errors are ignored.
 * In a study session the time also counts toward that session's minutes.
 */
export function useHeartbeat(
  courseId: string | null | undefined,
  enabled = true,
  studySessionId: string | null = null,
) {
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!enabled) return;
    const time = new ActiveTime(Date.now());
    const visible = () => document.visibilityState === "visible";

    const send = (wasVisible: boolean, keepalive = false) => {
      time.tick(Date.now(), wasVisible);
      const seconds = time.take();
      if (seconds <= 0) return;
      sendHeartbeat(
        {
          course_id: courseId ?? null,
          active_seconds: seconds,
          study_session_id: studySessionId,
        },
        keepalive,
      )
        .then(() => {
          // Until today counts, the header's streak may be about to change.
          const streak = queryClient.getQueryData<Streak>(keys.streak());
          if (streak && !streak.today_done) {
            void queryClient.invalidateQueries({ queryKey: keys.streak() });
          }
        })
        .catch(() => {});
    };

    const onInput = () => time.input(Date.now());
    const onVisibility = () => {
      if (visible()) {
        time.tick(Date.now(), false); // the hidden time doesn't count
        time.input(Date.now()); // coming back counts as doing something
      } else {
        send(true, true);
      }
    };
    const onPageHide = () => send(visible(), true);

    const timer = window.setInterval(() => send(visible()), BEAT_MS);
    for (const name of INPUTS) {
      window.addEventListener(name, onInput, { capture: true, passive: true });
    }
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("pagehide", onPageHide);
    return () => {
      window.clearInterval(timer);
      for (const name of INPUTS)
        window.removeEventListener(name, onInput, { capture: true });
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pagehide", onPageHide);
      send(visible(), true); // leaving the page: what is left of this beat
    };
  }, [courseId, enabled, studySessionId, queryClient]);
}
