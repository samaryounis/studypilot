import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createCourse, getCourse, listCourses } from "@/lib/api/courses";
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
