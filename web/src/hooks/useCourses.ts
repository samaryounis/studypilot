import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createCourse,
  deleteCourse,
  getCourse,
  listCourses,
  renameCourse,
} from "@/lib/api/courses";
import { keys } from "@/lib/queryKeys";

export function useCourses() {
  return useQuery({ queryKey: keys.courses(), queryFn: listCourses });
}

export function useCourse(courseId: string) {
  return useQuery({ queryKey: keys.course(courseId), queryFn: () => getCourse(courseId) });
}

export function useCreateCourse() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createCourse,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.courses() }),
  });
}

export function useRenameCourse(courseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => renameCourse(courseId, { name }),
    // Invalidating "courses" also covers this course's detail (its key starts with it).
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.courses() }),
  });
}

export function useDeleteCourse(courseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => deleteCourse(courseId),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: keys.course(courseId) });
      queryClient.removeQueries({ queryKey: keys.progress(courseId) });
      return queryClient.invalidateQueries({ queryKey: keys.courses(), exact: true });
    },
  });
}
