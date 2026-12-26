"use client";

import { useExportData } from "@/hooks/useSettings";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote } from "@/components/ui/Feedback";

/** Download everything the app keeps about me. */
export function DataCard() {
  const download = useExportData();
  return (
    <Card>
      <CardTitle>Your data</CardTitle>
      <p className="mt-2 text-sm text-stone-600">
        One JSON file with your profile, courses, quizzes and answers, mock
        exams, flashcards and reviews, tutor chats, study plans, events, tasks
        and study time. The slides and old exams you uploaded aren’t in it, only
        their names.
      </p>
      {download.isError && (
        <div className="mt-3">
          <ErrorNote error={download.error} />
        </div>
      )}
      <Button
        variant="secondary"
        className="mt-4"
        onClick={() => download.mutate()}
        disabled={download.isPending}
      >
        {download.isPending ? "Preparing your file…" : "Download my data"}
      </Button>
    </Card>
  );
}
