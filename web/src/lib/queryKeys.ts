// One place for React Query cache keys, so a mutation can invalidate exactly
// what it changed.
export const keys = {
  me: () => ["me"] as const,
  adminUsers: () => ["admin", "users"] as const,
  adminUsage: (days: number) => ["admin", "usage", days] as const,
  courses: () => ["courses"] as const,
  course: (courseId: string) => ["courses", courseId] as const,
  materials: (courseId: string) => ["courses", courseId, "materials"] as const,
  // Under the course: a new file may cover an old exam's missing ideas.
  pastPapers: (courseId: string) =>
    ["courses", courseId, "past-papers"] as const,
  materialPage: (materialId: string, page: number) =>
    ["materials", materialId, "pages", page] as const,
  slideView: (materialId: string) => ["materials", materialId, "view"] as const,
  slideFile: (materialId: string) => ["materials", materialId, "file"] as const,
  slideNotes: (materialId: string) =>
    ["materials", materialId, "notes"] as const,
  // Cards and the review schedule are the student's own.
  flashcards: (materialId?: string) =>
    materialId
      ? (["flashcards", materialId] as const)
      : (["flashcards"] as const),
  reviewCount: () => ["review", "count"] as const,
  reviewDue: () => ["review", "due"] as const,
  // Under "planner": any change to an event, task or reminder refreshes all of it.
  events: (filter: object = {}) => ["planner", "events", filter] as const,
  tasks: (status: string, courseId?: string) =>
    ["planner", "tasks", status, courseId ?? ""] as const,
  notifications: () => ["notifications"] as const,
  notificationCount: () => ["notifications", "count"] as const,
  chatThreads: (courseId: string) => ["courses", courseId, "chat"] as const,
  chatMessages: (threadId: string) => ["chat", threadId, "messages"] as const,
  quiz: (quizId: string) => ["quizzes", quizId] as const,
  // Under "study": a change to one session refreshes the open list too.
  studySession: (sessionId: string) => ["study", sessionId] as const,
  openStudySessions: () => ["study", "open"] as const,
  exam: (examId: string) => ["exams", examId] as const,
  exams: (courseId: string) => ["exams", "course", courseId] as const,
  progress: (courseId: string) => ["progress", courseId] as const,
  allProgress: () => ["progress"] as const,
  // Under "progress": answers move it, so refreshProgress() refreshes it too.
  roadmap: (courseId: string) => ["progress", courseId, "roadmap"] as const,
  group: ["group"] as const,
  // Under "plans": ticking an item on the home page refreshes the course's plan.
  plan: (courseId: string) => ["plans", "course", courseId] as const,
  todayPlans: () => ["plans", "today"] as const,
  streak: () => ["streak"] as const,
  stats: () => ["stats"] as const,
  statsActivity: (from: string, to: string, courseId: string | null) =>
    ["stats", "activity", from, to, courseId ?? "all"] as const,
  statsOverview: (from: string, to: string, courseId: string | null) =>
    ["stats", "overview", from, to, courseId ?? "all"] as const,
  weakTopics: (courseId: string | null) =>
    ["stats", "weak", courseId ?? "all"] as const,
  usage: () => ["usage"] as const,
  invite: () => ["admin", "invite"] as const,
};
