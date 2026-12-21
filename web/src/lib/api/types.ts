// Friendly names for the generated backend types (schema.d.ts comes from
// `pnpm gen:api`; never edit it by hand).
import type { components } from "./schema";

type S = components["schemas"];

export type Course = S["CourseOut"];
export type CourseDetail = S["CourseDetailOut"];
export type CourseCreate = S["CourseCreate"];
export type CourseUpdate = S["CourseUpdate"];
export type Material = S["MaterialOut"];
export type MaterialUploaded = S["MaterialUploadedOut"];
export type PageContent = S["PageContentOut"];
export type Citation = S["CitationOut"];
export type AskRequest = S["AskRequest"];
export type AskResponse = S["AskResponse"];
export type Quiz = S["QuizOut"];
export type QuizItem = S["QuizItemOut"];
export type QuizCreate = S["QuizCreate"];
export type QuizTime = S["QuizTimeOut"];
export type AnswerSubmit = S["AnswerSubmit"];
export type AnswerFeedback = S["AnswerFeedbackOut"];
export type QuizFinish = S["QuizFinishOut"];
export type Verdict = S["ItemResultOut"]["verdict"];
export type ChatThread = S["ThreadOut"];
export type ChatMessageOut = S["MessageOut"];
export type SendMessageOut = S["SendMessageOut"];
export type Me = S["MeOut"];
export type AllowedUser = S["AllowedUserOut"];
export type AccessGranted = S["AccessGrantedOut"];
export type PasswordReset = S["PasswordResetOut"];
export type CourseProgress = S["CourseProgressOut"];
export type WeakSpot = S["WeakSpotOut"];
export type Roadmap = S["RoadmapOut"];
export type Topic = S["TopicOut"];
export type Streak = S["StreakOut"];
export type ReviewQuizCreate = S["ReviewQuizCreate"];
export type Usage = S["UsageOut"];
export type Invite = S["InviteOut"];
export type SignupRequest = S["SignupRequest"];
export type SignupOut = S["SignupOut"];
export type SlideView = S["SlideViewOut"];
export type SlideNotes = S["SlideNotesOut"];
export type SlideNotesIn = S["SlideNotesIn"];
export type Stroke = S["StrokeIn"];
export type SlideNote = S["NoteIn"];
