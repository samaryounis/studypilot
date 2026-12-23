import { ExamRunner } from "@/components/exam/ExamRunner";

export default async function ExamPage({
  params,
}: {
  params: Promise<{ examId: string }>;
}) {
  const { examId } = await params;
  return <ExamRunner examId={examId} />;
}
