import { SlideReader } from "@/components/reader/SlideReader";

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
  return <SlideReader materialId={materialId} startPage={Number.isInteger(n) && n > 0 ? n : 1} />;
}
