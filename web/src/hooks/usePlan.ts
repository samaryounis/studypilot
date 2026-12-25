import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createPlan,
  deletePlan,
  getActivePlan,
  getTodayPlans,
  regeneratePlan,
  updatePlanItem,
} from "@/lib/api/plans";
import type {
  PlanItem,
  PlanItemUpdate,
  PlanRegenerate,
  StudyPlan,
  TodayPlan,
} from "@/lib/api/types";
import { keys } from "@/lib/queryKeys";

/** The course's study plan, or null when it has none yet. */
export function usePlan(courseId: string) {
  return useQuery({
    queryKey: keys.plan(courseId),
    queryFn: () => getActivePlan(courseId),
  });
}

/** Today's items of every course's plan, for the home page. */
export function useTodayPlans() {
  return useQuery({ queryKey: keys.todayPlans(), queryFn: getTodayPlans });
}

/** A plan the server just sent becomes the course's; the home page's list
 * is read again. */
function useKeepPlan(courseId: string) {
  const queryClient = useQueryClient();
  return (plan: StudyPlan | null) => {
    queryClient.setQueryData(keys.plan(courseId), plan);
    void queryClient.invalidateQueries({ queryKey: keys.todayPlans() });
  };
}

export function useCreatePlan(courseId: string) {
  const keep = useKeepPlan(courseId);
  return useMutation({ mutationFn: createPlan, onSuccess: keep });
}

export function useRegeneratePlan(courseId: string) {
  const keep = useKeepPlan(courseId);
  return useMutation({
    mutationFn: ({ planId, ...body }: PlanRegenerate & { planId: string }) =>
      regeneratePlan(planId, body),
    onSuccess: keep,
  });
}

export function useDeletePlan(courseId: string) {
  const keep = useKeepPlan(courseId);
  return useMutation({ mutationFn: deletePlan, onSuccess: () => keep(null) });
}

/** Tick, untick or move an item. A tick shows at once, in the course's plan
 * and on the home page; both are read again once the server answers. */
export function useUpdatePlanItem(courseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: PlanItemUpdate & { id: string }) =>
      updatePlanItem(id, body),
    onMutate: async ({ id, done }) => {
      if (done === undefined || done === null) return;
      await queryClient.cancelQueries({ queryKey: ["plans"] });
      const tick = (item: PlanItem) =>
        item.id === id ? { ...item, done } : item;
      queryClient.setQueryData<StudyPlan | null>(keys.plan(courseId), (plan) =>
        plan
          ? {
              ...plan,
              days: plan.days.map((d) => ({ ...d, items: d.items.map(tick) })),
            }
          : plan,
      );
      queryClient.setQueryData<TodayPlan[]>(keys.todayPlans(), (plans) =>
        plans?.map((p) => ({ ...p, items: p.items.map(tick) })),
      );
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["plans"] }),
  });
}
