import { CourseTabs, type CourseTab } from "@/components/course/CourseTabs";

const TABS: CourseTab[] = [
  "materials",
  "roadmap",
  "plan",
  "ask",
  "quiz",
  "exam",
];

export default async function CoursePage({
  params,
  searchParams,
}: {
  params: Promise<{ courseId: string }>;
  searchParams: Promise<{
    tab?: string;
    material?: string;
    from?: string;
    to?: string;
  }>;
}) {
  const { courseId } = await params;
  const { tab, material, from, to } = await searchParams;
  const active = TABS.find((t) => t === tab) ?? "materials";
  return (
    <CourseTabs
      courseId={courseId}
      tab={active}
      materialId={material}
      from={from}
      to={to}
    />
  );
}
