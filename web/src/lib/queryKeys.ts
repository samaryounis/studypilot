// One place for React Query cache keys, so a mutation can invalidate exactly
// what it changed.
export const keys = {
  courses: () => ["courses"] as const,
  course: (courseId: string) => ["courses", courseId] as const,
  materials: (courseId: string) => ["courses", courseId, "materials"] as const,
  materialPage: (materialId: string, page: number) =>
    ["materials", materialId, "pages", page] as const,
  quiz: (quizId: string) => ["quizzes", quizId] as const,
};
