import { StudySessionView } from "@/components/study/StudySessionView";

export default async function StudySessionPage({
  params,
}: {
  params: Promise<{ sessionId: string }>;
}) {
  const { sessionId } = await params;
  return <StudySessionView sessionId={sessionId} />;
}
