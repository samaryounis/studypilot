"""Whole-account data: the profile, everything a person owns (for the data
export), and deleting it all when they delete their account."""

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import delete, inspect, select
from sqlalchemy.dialects.postgresql import insert

from app.db.models import (
    Attempt,
    ChatImport,
    ChatMessage,
    ChatSummary,
    ChatSummaryItem,
    ChatSummaryItemState,
    ChatThread,
    Course,
    CourseMember,
    Event,
    Exam,
    ExamItem,
    Flashcard,
    LLMUsage,
    Material,
    Notification,
    PastPaper,
    Profile,
    Question,
    Quiz,
    QuizItem,
    Reminder,
    ReviewItem,
    ReviewLog,
    SlideAnnotation,
    StudyPlan,
    StudyPlanItem,
    StudySession,
    StudySessionSection,
    StudyTime,
    Task,
    UserTopicProgress,
)
from app.repositories.base import BaseRepository

# Rows that belong to one person: (section in the export, model, owner column).
_OWNED = (
    ("events", Event, Event.user_id),
    ("tasks", Task, Task.user_id),
    ("reminders", Reminder, Reminder.user_id),
    ("notifications", Notification, Notification.user_id),
    ("quizzes", Quiz, Quiz.user_id),
    ("answers", Attempt, Attempt.user_id),
    ("mock_exams", Exam, Exam.user_id),
    ("flashcards", Flashcard, Flashcard.user_id),
    ("review_cards", ReviewItem, ReviewItem.user_id),
    ("reviews", ReviewLog, ReviewLog.user_id),
    ("tutor_chats", ChatThread, ChatThread.user_id),
    ("study_plans", StudyPlan, StudyPlan.user_id),
    ("study_sessions", StudySession, StudySession.user_id),
    ("study_time", StudyTime, StudyTime.user_id),
    ("topics_done", UserTopicProgress, UserTopicProgress.user_id),
    ("slide_drawings", SlideAnnotation, SlideAnnotation.user_id),
    ("past_papers", PastPaper, PastPaper.user_id),
    ("files_uploaded", Material, Material.uploaded_by),
    ("group_chats", ChatImport, ChatImport.imported_by),
    ("group_summaries", ChatSummary, ChatSummary.created_by),
    ("group_item_choices", ChatSummaryItemState, ChatSummaryItemState.user_id),
    ("ai_usage", LLMUsage, LLMUsage.user_id),
)

# Rows under those: (section, model, link to the parent, the parent's key,
# the parent's owner column).
_CHILDREN = (
    ("quiz_questions", QuizItem, QuizItem.quiz_id, Quiz.id, Quiz.user_id),
    ("mock_exam_questions", ExamItem, ExamItem.exam_id, Exam.id, Exam.user_id),
    ("tutor_messages", ChatMessage, ChatMessage.thread_id, ChatThread.id, ChatThread.user_id),
    (
        "study_session_steps",
        StudySessionSection,
        StudySessionSection.session_id,
        StudySession.id,
        StudySession.user_id,
    ),
    (
        "study_plan_items",
        StudyPlanItem,
        StudyPlanItem.plan_id,
        StudyPlan.id,
        StudyPlan.user_id,
    ),
    (
        "group_summary_items",
        ChatSummaryItem,
        ChatSummaryItem.summary_id,
        ChatSummary.id,
        ChatSummary.created_by,
    ),
)

# Left out of the export: where files sit in storage (internal), and the
# classmates' messages in an imported group chat (the student has the
# original, and the copy here is deleted after 30 days anyway).
_LEFT_OUT: dict[type, set[str]] = {
    Material: {"storage_path", "view_path"},
    PastPaper: {"files"},
    ChatImport: {"messages"},
}

# The questions the person answered or was given, so the answers make sense.
_QUESTION_FIELDS = (
    "id",
    "course_id",
    "type",
    "question",
    "options",
    "correct_index",
    "correct_indexes",
    "reference_answer",
    "key_points",
    "explanation",
)


class AccountRepository(BaseRepository):
    async def get_profile(self, user_id: UUID) -> Profile | None:
        return await self._one_or_none(select(Profile).where(Profile.id == user_id))

    async def upsert_profile(
        self, user_id: UUID, display_name_default: str, can_create_course: bool = False
    ) -> Profile:
        # Safe if two first requests race. On an existing row only the
        # course-creation flag may change, and only from false to true.
        stmt = insert(Profile).values(
            id=user_id,
            display_name=display_name_default,
            can_create_course=can_create_course,
        )
        await self.session.execute(
            stmt.on_conflict_do_update(
                index_elements=[Profile.id],
                set_={
                    "can_create_course": Profile.can_create_course | stmt.excluded.can_create_course
                },
            )
        )
        return self._require(await self.get_profile(user_id), "Profile")

    async def update_profile(self, user_id: UUID, fields: dict[str, Any]) -> Profile:
        profile = self._require(await self.get_profile(user_id), "Profile")
        for name, value in fields.items():
            setattr(profile, name, value)
        await self.session.flush()
        await self.session.refresh(profile)
        return profile

    # ---- the data export -------------------------------------------------

    async def export_all(self, user_id: UUID) -> dict[str, list[dict[str, Any]]]:
        """Every row this person owns, as plain JSON values, by section."""
        data: dict[str, list[dict[str, Any]]] = {"courses": await self._courses(user_id)}
        for section, model, owner in _OWNED:
            rows = await self.session.scalars(
                select(model).where(owner == user_id).order_by(*_order(model))
            )
            data[section] = [row_to_plain(row, _LEFT_OUT.get(model, set())) for row in rows]
        for section, model, link, parent_key, parent_owner in _CHILDREN:
            parents = select(parent_key).where(parent_owner == user_id)
            rows = await self.session.scalars(
                select(model).where(link.in_(parents)).order_by(*_order(model))
            )
            data[section] = [row_to_plain(row) for row in rows]
        data["questions"] = await self._questions_seen(user_id)
        return data

    async def _courses(self, user_id: UUID) -> list[dict[str, Any]]:
        rows = await self.session.execute(
            select(Course, CourseMember.role, CourseMember.joined_at)
            .join(CourseMember, CourseMember.course_id == Course.id)
            .where(CourseMember.user_id == user_id)
            .order_by(CourseMember.joined_at)
        )
        return [
            {
                **row_to_plain(course, {"invite_code", "created_by"}),
                "role": role,
                "joined_at": plain(joined_at),
            }
            for course, role, joined_at in rows
        ]

    async def _questions_seen(self, user_id: UUID) -> list[dict[str, Any]]:
        answered = select(Attempt.question_id).where(Attempt.user_id == user_id)
        given = (
            select(QuizItem.question_id)
            .join(Quiz, Quiz.id == QuizItem.quiz_id)
            .where(Quiz.user_id == user_id)
        )
        rows = await self.session.scalars(
            select(Question)
            .where(Question.id.in_(answered.union(given)))
            .order_by(Question.created_at)
        )
        return [{name: plain(getattr(q, name)) for name in _QUESTION_FIELDS} for q in rows]

    # ---- deleting an account ---------------------------------------------

    async def solo_course_ids(self, user_id: UUID) -> list[UUID]:
        """The courses this person is in with no one else: nobody else loses
        anything when they go. Courses shared with others stay."""
        others = select(CourseMember.course_id).where(CourseMember.user_id != user_id)
        return list(
            await self.session.scalars(
                select(CourseMember.course_id).where(
                    CourseMember.user_id == user_id, CourseMember.course_id.not_in(others)
                )
            )
        )

    async def stored_files(self, user_id: UUID, course_ids: Sequence[UUID]) -> list[str]:
        """Where the files that go with the account sit in storage: the
        person's old exams, and the slides of the courses that go."""
        paths: list[str] = []
        for files in await self.session.scalars(
            select(PastPaper.files).where(PastPaper.user_id == user_id)
        ):
            paths += [f["path"] for f in files or [] if f.get("path")]
        if course_ids:
            rows = await self.session.execute(
                select(Material.storage_path, Material.view_path).where(
                    Material.course_id.in_(course_ids)
                )
            )
            for storage_path, view_path in rows:
                paths += [p for p in (storage_path, view_path) if p]
        return paths

    async def delete_personal_data(self, user_id: UUID, course_ids: Sequence[UUID]) -> None:
        """Delete the courses that go and the profile. The database deletes
        the rest with them (every personal table points at the profile, and a
        course's files, topics and questions at the course). In courses that
        stay, the files the person uploaded stay, without their name."""
        if course_ids:
            await self.session.execute(
                delete(Course).where(Course.id.in_(course_ids)),
                execution_options={"synchronize_session": False},
            )
        await self.session.execute(
            delete(Profile).where(Profile.id == user_id),
            execution_options={"synchronize_session": False},
        )
        self.session.expunge_all()  # the objects loaded so far are gone


def _order(model: type) -> list:
    """Oldest first where rows have a creation time, else in their own order
    (a position); the key keeps it stable."""
    table = model.__table__  # type: ignore[attr-defined]
    first = [table.c[name] for name in ("created_at", "position") if name in table.c]
    return [*first, *table.primary_key.columns]


def row_to_plain(row: object, left_out: set[str] | frozenset[str] = frozenset()) -> dict:
    """A database row as JSON values (ids and times as text)."""
    return {
        attr.key: plain(getattr(row, attr.key))
        for attr in inspect(row).mapper.column_attrs
        if attr.key not in left_out
    }


def plain(value: Any) -> Any:
    if isinstance(value, UUID | Decimal):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    return value
