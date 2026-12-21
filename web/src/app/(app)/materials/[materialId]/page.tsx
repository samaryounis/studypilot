import { SlideReader } from "@/components/reader/SlideReader";

export default async function MaterialPage({
  params,
  searchParams,
}: {
  params: Promise<{ materialId: string }>;
  searchParams: Promise<{ page?: string; to?: string }>;
}) {
  const { materialId } = await params;
  const { page, to } = await searchParams;
  const from = Number(page);
  const last = Number(to);
  const start = Number.isInteger(from) && from > 0 ? from : 1;
  // ?to= comes from a roadmap topic: slides page..to.
  const topic =
    Number.isInteger(last) && last >= start ? { from: start, to: last } : null;
  return (
    <SlideReader materialId={materialId} startPage={start} topic={topic} />
  );
}
