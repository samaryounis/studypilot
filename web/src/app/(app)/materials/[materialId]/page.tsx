import { PageViewer } from "@/components/viewer/PageViewer";

export default async function MaterialPage({
  params,
  searchParams,
}: {
  params: Promise<{ materialId: string }>;
  searchParams: Promise<{ page?: string }>;
}) {
  const { materialId } = await params;
  const { page } = await searchParams;
  const n = Number(page);
  return <PageViewer materialId={materialId} page={Number.isInteger(n) && n > 0 ? n : 1} />;
}
