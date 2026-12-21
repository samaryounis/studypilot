import { QuizRunner } from "@/components/study/QuizRunner";

export default async function QuizPage({
  params,
  searchParams,
}: {
  params: Promise<{ quizId: string }>;
  searchParams: Promise<{ asked?: string }>;
}) {
  const { quizId } = await params;
  // How many questions the student asked for (set by the quiz form), so the
  // page can say when the slides had enough for fewer.
  const asked = Number((await searchParams).asked) || undefined;
  return <QuizRunner quizId={quizId} asked={asked} />;
}
