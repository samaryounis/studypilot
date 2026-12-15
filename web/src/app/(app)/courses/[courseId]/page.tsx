import { CourseTabs, type CourseTab } from "@/components/course/CourseTabs";

const TABS: CourseTab[] = ["materials", "ask", "quiz"];

export default async function CoursePage({
  params,
  searchParams,
}: {
  params: Promise<{ courseId: string }>;
  searchParams: Promise<{ tab?: string; material?: string }>;
}) {
  const { courseId } = await params;
  const { tab, material } = await searchParams;
  const active = TABS.find((t) => t === tab) ?? "materials";
  return <CourseTabs courseId={courseId} tab={active} materialId={material} />;
}
