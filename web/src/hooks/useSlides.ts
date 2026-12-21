import { useQuery } from "@tanstack/react-query";
import { getSlideNotes, getSlideView } from "@/lib/api/slides";
import { keys } from "@/lib/queryKeys";

/** Can the real slides be shown? Asks again every 4 s while a PowerPoint
 * file is being turned into a PDF (the first time it is opened). */
export function useSlideView(materialId: string) {
  return useQuery({
    queryKey: keys.slideView(materialId),
    queryFn: () => getSlideView(materialId),
    refetchInterval: (query) => (query.state.data?.status === "preparing" ? 4000 : false),
  });
}

/** The student's own drawings and notes on each slide of the file. */
export function useSlideNotes(materialId: string) {
  return useQuery({
    queryKey: keys.slideNotes(materialId),
    queryFn: () => getSlideNotes(materialId),
    staleTime: Infinity, // only this page changes them, and it keeps its own copy
  });
}
