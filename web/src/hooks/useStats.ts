"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  getActivity,
  getOverview,
  getWeakTopics,
  type StatsRange,
} from "@/lib/api/stats";
import { keys } from "@/lib/queryKeys";

/** The numbers for a range of days, in one course or all. While a new range
 * loads, the last one stays on screen. */
export function useStats(range: StatsRange) {
  const { from, to, courseId } = range;
  const activity = useQuery({
    queryKey: keys.statsActivity(from, to, courseId),
    queryFn: () => getActivity(range),
    placeholderData: keepPreviousData,
  });
  const overview = useQuery({
    queryKey: keys.statsOverview(from, to, courseId),
    queryFn: () => getOverview(range),
    placeholderData: keepPreviousData,
  });
  return { activity, overview };
}

/** The last 26 weeks of all courses, for the heatmap. */
export function useStudyDays(from: string, to: string) {
  return useQuery({
    queryKey: keys.statsActivity(from, to, null),
    queryFn: () => getActivity({ from, to, courseId: null }),
  });
}

export function useWeakTopics(courseId: string | null) {
  return useQuery({
    queryKey: keys.weakTopics(courseId),
    queryFn: () => getWeakTopics(courseId),
    placeholderData: keepPreviousData,
  });
}
