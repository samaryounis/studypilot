"""PlannerAssistant: the chat's planner side. "What's due?" is answered from
the student's own events and tasks (no AI). "Remind me to study chapter 3
tomorrow at 8" is read by the AI (P10), and then this code, not the AI,
creates the task or event, so the reply always shows exactly what was added.
Messages that do not look like planner requests never reach it."""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from app.ai.generators.planner_reader import PlannerReader
from app.ai.schemas import PlannerItemLLM
from app.core.clock import Clock
from app.core.types import CurrentUser
from app.domain.planner_intent import is_whats_due, looks_like_planner
from app.domain.time_windows import due_label
from app.repositories.account_repo import AccountRepository
from app.repositories.course_repo import CourseRepository
from app.schemas.chat import ChatActionOut
from app.schemas.planner import WEEK_MINUTES, EventIn, ReminderSpec, TaskIn
from app.services.event_service import EventService
from app.services.task_service import TaskService

DEFAULT_TZ = "Africa/Cairo"
LIST_DAYS = 14
OVERDUE_DAYS = 7
UNDATED_SHOWN = 5
ICON = {
    "quiz": "📝",
    "assignment": "📄",
    "project": "🛠️",
    "exam": "🎓",
    "deadline": "⏰",
    "other": "📌",
}


@dataclass
class PlannerReply:
    text: str
    actions: list[ChatActionOut] = field(default_factory=list)
    prompt_version: str | None = None


def _iso(text: str) -> str:
    """Keeps an Arabic title (or one mixing Arabic and English) in its own
    direction inside an English line, instead of being shuffled around it."""
    return f"\u2068{text}\u2069"


def _date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def _time(value: str | None) -> time | None:
    try:
        return time.fromisoformat(value) if value else None
    except ValueError:
        return None


class PlannerAssistant:
    def __init__(
        self,
        reader: PlannerReader,
        events: EventService,
        tasks: TaskService,
        courses: CourseRepository,
        accounts: AccountRepository,
        clock: Clock,
    ):
        self.reader = reader
        self.events = events
        self.tasks = tasks
        self.courses = courses
        self.accounts = accounts
        self.clock = clock

    async def reply(self, user_id: UUID, course_id: UUID, message: str) -> PlannerReply | None:
        """A planner reply, or None when the message is for the tutor."""
        # The planner services only need the student's id.
        user = CurrentUser(id=user_id, email="")
        if is_whats_due(message):
            return await self._list(user)
        if not looks_like_planner(message):
            return None
        tz = await self._tz(user_id)
        mine = {c.name: c.id for c, _ in await self.courses.list_for_user(user_id)}
        local_now = self.clock.now().astimezone(ZoneInfo(tz))
        intent = await self.reader.read(message, local_now, tz, list(mine))
        version = self.reader_version()
        if intent.intent == "list":
            reply = await self._list(user)
        elif intent.intent == "add" and intent.items:
            reply = await self._add(user, course_id, intent.items, tz, mine)
        else:
            return None
        reply.prompt_version = version
        return reply

    def reader_version(self) -> str:
        return self.reader.prompts.get("p10_planner").version_tag

    # ---- "what's due?" ----

    async def _list(self, user: CurrentUser) -> PlannerReply:
        now = self.clock.now()
        tz = await self._tz(user.id)
        events = await self.events.list(
            user,
            start=now - timedelta(days=OVERDUE_DAYS),
            end=now + timedelta(days=LIST_DAYS),
        )
        soon = now + timedelta(days=LIST_DAYS)
        tasks = await self.tasks.list(user, status="open")
        dated = [t for t in tasks if t.due_at and t.due_at <= soon]
        undated = [t for t in tasks if not t.due_at][:UNDATED_SHOWN]

        def when(at: datetime, all_day: bool) -> str:
            label = due_label(at, now, tz, all_day)
            zone = ZoneInfo(tz)
            overdue = (
                at.astimezone(zone).date() < now.astimezone(zone).date() if all_day else at < now
            )
            return f"**Overdue** · {label}" if overdue else label

        lines: list[str] = []
        if events:
            lines.append(f"**Coming up (next {LIST_DAYS} days)**")
            for e in events:
                course = f" · {e.course_name}" if e.course_name else ""
                lines.append(
                    f"- {ICON.get(e.type, '📌')} {_iso(e.title)}{course}"
                    f" — {when(e.starts_at, e.all_day)}"
                )
        if dated or undated:
            if lines:
                lines.append("")
            lines.append("**To do**")
            for t in dated:
                lines.append(f"- {_iso(t.title)} — due {when(t.due_at, t.all_day)}")
            for t in undated:
                lines.append(f"- {_iso(t.title)}")
        if not lines:
            return PlannerReply(
                "Nothing coming up in the next two weeks, and your to-do list is empty. "
                'Tell me things like "remind me to study chapter 3 tomorrow at 8" or '
                '"add a quiz on Thursday", and I\'ll put them in your planner.'
            )
        return PlannerReply("\n".join(lines).strip())

    # ---- "add ..." ----

    async def _add(
        self,
        user: CurrentUser,
        course_id: UUID,
        items: list[PlannerItemLLM],
        tz: str,
        mine: dict[str, UUID],
    ) -> PlannerReply:
        zone = ZoneInfo(tz)
        now = self.clock.now()
        actions: list[ChatActionOut] = []
        lines: list[str] = []
        notes: list[str] = []
        for item in items:
            title = " ".join(item.title.split())[:200]
            if not title:
                continue
            day, at = _date(item.date), _time(item.time)
            when_at = datetime.combine(day, at or time(0, 0), zone) if day else None
            all_day = at is None
            course = self._course(item.course, mine) or course_id
            reminders = self._reminders(item, when_at, all_day, zone)
            if item.remind and when_at is None:
                notes.append(f'"{title}" has no date, so I couldn\'t set a reminder.')

            if item.kind == "event":
                if when_at is None:
                    notes.append(f'I need a date for "{title}". Tell me when it is.')
                    continue
                out = await self.events.create(
                    user,
                    EventIn(
                        title=title,
                        type=item.event_type or "other",
                        starts_at=when_at,
                        all_day=all_day,
                        course_id=course,
                        reminders=reminders,
                    ),
                    source="chat",
                )
                word = (item.event_type or "other").capitalize()
                icon = ICON.get(item.event_type or "other", "📌")
                head = f"{icon} {word if word != 'Other' else 'Event'}: **{_iso(title)}**"
            else:
                out = await self.tasks.create(
                    user,
                    TaskIn(
                        title=title,
                        due_at=when_at,
                        all_day=all_day,
                        course_id=course,
                        reminders=reminders,
                    ),
                    source="chat",
                )
                head = f"✅ To do: **{_iso(title)}**"

            label = due_label(when_at, now, tz, all_day) if when_at else None
            has_reminder = any(not r.sent for r in out.reminders)
            if reminders and not has_reminder:
                notes.append(f'The reminder time for "{title}" has already passed.')
            bell = " 🔔" if has_reminder else ""
            lines.append(f"- {head}" + (f" — {label}" if label else "") + bell)
            actions.append(
                ChatActionOut(
                    kind=item.kind, id=out.id, title=title, when=label, reminder=has_reminder
                )
            )

        if not actions:
            text = " ".join(notes) or "I couldn't tell what to add. Try again with a date?"
            return PlannerReply(text)
        text = "Added to your planner:\n" + "\n".join(lines)
        if notes:
            text += "\n\n" + " ".join(notes)
        text += "\n\nWrong time or title? Press Undo below, or change it in the Planner."
        return PlannerReply(text, actions)

    @staticmethod
    def _course(name: str | None, mine: dict[str, UUID]) -> UUID | None:
        if not name:
            return None
        wanted = name.casefold().strip()
        for course_name, cid in mine.items():
            have = course_name.casefold()
            if wanted == have or wanted in have or have in wanted:
                return cid
        return None

    def _reminders(
        self, item: PlannerItemLLM, when_at: datetime | None, all_day: bool, zone: ZoneInfo
    ) -> list[ReminderSpec]:
        """What "remind me" means: at the time itself for a task, an hour
        before an event; for a day with no time, the evening before an event
        or 9 AM that day for a task. A stated "N minutes before" wins."""
        if not item.remind or when_at is None:
            return []
        if item.remind_before_minutes is not None:
            minutes = min(max(0, item.remind_before_minutes), 4 * WEEK_MINUTES)
            return [ReminderSpec(before_minutes=minutes)]
        if item.kind == "event":
            return [ReminderSpec(before_minutes=240 if all_day else 60)]
        if all_day:
            return [ReminderSpec(at=datetime.combine(when_at.date(), time(9, 0), zone))]
        return [ReminderSpec(before_minutes=0)]

    async def _tz(self, user_id: UUID) -> str:
        profile = await self.accounts.get_profile(user_id)
        return profile.timezone if profile and profile.timezone else DEFAULT_TZ
