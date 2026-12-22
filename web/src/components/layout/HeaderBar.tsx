"use client";

import Link from "next/link";
import { useSession } from "@/hooks/useSession";
import { authEnabled } from "@/lib/supabase/client";
import { UserMenu } from "@/components/auth/UserMenu";
import { StreakBadge } from "@/components/progress/StreakBadge";
import { ReviewButton } from "@/components/flashcards/ReviewButton";
import { GroupButton } from "@/components/group/GroupButton";
import { NotificationBell } from "@/components/planner/NotificationBell";
import { CourseNav } from "./CourseNav";
import { Logo } from "./Logo";

/** Logo, the course pills, review, the streak, the bell and the account menu. */
export function HeaderBar() {
  const { session } = useSession();
  const signedIn = !authEnabled || Boolean(session);
  return (
    <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 sm:flex-nowrap sm:gap-x-4 sm:px-8 sm:py-4">
      <Link href="/" className="shrink-0" aria-label="StudyPilot home">
        <Logo />
      </Link>
      {signedIn && (
        <>
          <div className="order-last w-full min-w-0 sm:order-none sm:ms-3 sm:w-auto sm:flex-1">
            <CourseNav />
          </div>
          <div className="ms-auto flex shrink-0 items-center gap-2.5 sm:ms-0">
            <GroupButton />
            <ReviewButton />
            <StreakBadge />
            <NotificationBell />
            <UserMenu />
          </div>
        </>
      )}
    </div>
  );
}
