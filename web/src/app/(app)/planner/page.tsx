import { PlannerPage } from "@/components/planner/PlannerPage";

export default async function Planner({
  searchParams,
}: {
  searchParams: Promise<{ tab?: string }>;
}) {
  const { tab } = await searchParams;
  return <PlannerPage tab={tab === "tasks" ? "tasks" : "events"} />;
}
