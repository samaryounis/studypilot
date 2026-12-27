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

/**
 * Logo, the course pills, review, the streak, the bell and the account menu.
 * One row on a computer; on a tablet or phone the pills get a row of their own
 * below, so the buttons don't squeeze them out.
 */
export function HeaderBar() {
  const { session } = useSession();
  const signedIn = !authEnabled || Boolean(session);
  return (
    <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 sm:gap-x-4 sm:px-8 sm:py-4 lg:flex-nowrap">
      <Link href="/" className="shrink-0" aria-label="StudyPilot home">
        <Logo />
      </Link>
      {signedIn && (
        <>
          <div className="order-last w-full min-w-0 lg:order-none lg:ms-3 lg:w-auto lg:flex-1">
            <CourseNav />
          </div>
          <div className="ms-auto flex shrink-0 items-center gap-2.5 lg:ms-0">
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
