"""SummaryService: the Group page. A student imports their exported class
group chats (WhatsApp, Telegram or both), usually the batch's groups about
all their courses; phone numbers and emails are removed at once, and the
messages are kept for 30 days at most. A newer export of a group they
already have replaces it. One summary reads all their chats: the last 1, 2
or 3 days, week, two weeks or month up to the newest message (quiet groups
need the longer ones), so an export from yesterday still works; it lists
deadlines, action items and announcements, each with the student's course
it is about when one fits, to add to their planner or dismiss. Chats and
summaries are the student's own: nobody else sees them.

Deviation from the plan, kept simple for now: no "map-reduce" for very long
chats; past the size limit only the newest messages are read."""

from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from app.ai.generators.chat_summarizer import ChatSummarizer
from app.core.clock import Clock
from app.core.errors import Conflict, NotFound, QuotaExceeded, ValidationFailed
from app.core.types import CurrentUser
from app.db.models import ChatImport, ChatSummary, ChatSummaryItem, ChatSummaryItemState
from app.domain.chat_export_parser import Message, last_n_days, name_from_filename, parse_chat
from app.repositories.account_repo import AccountRepository
from app.repositories.course_repo import CourseRepository
from app.repositories.summary_repo import SummaryRepository
from app.schemas.planner import EventIn, ReminderSpec, TaskIn
from app.schemas.summary import (
    AcceptOut,
    ChatImportOut,
    GroupOut,
    SummaryItemOut,
    SummaryOut,
)
from app.services.event_service import EventService
from app.services.task_service import TaskService

DEFAULT_TZ = "Africa/Cairo"
KEEP_DAYS = 30
MAX_MESSAGES = 50_000
MAX_CHATS = 5
EVENT_TYPES = {"quiz", "assignment", "project", "exam", "deadline", "other"}

UNREADABLE = (
    "We couldn't find any messages in this file. In WhatsApp open the group, "
    'tap ⋮ (or the group name on iPhone) → More → Export chat → "Without media", '
    "and upload the .txt or .zip file. From Telegram Desktop, export the chat "
    'history as "Machine-readable JSON" and upload result.json.'
)


def _date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value.strip()[:10]) if value else None
    except ValueError:
        return None


def _time(value: str | None) -> time | None:
    try:
        return time.fromisoformat(value.strip()[:5]) if value else None
    except ValueError:
        return None


def _when(day: str | None, at: str | None, zone: ZoneInfo) -> tuple[datetime | None, bool]:
    """(due time, all day) from the model's date and time in the student's zone."""
    d = _date(day)
    if d is None:
        return None, False
    t = _time(at)
    return datetime.combine(d, t or time(0, 0), zone), t is None


def _message_at(value: str | None, zone: ZoneInfo) -> datetime | None:
    try:
        return datetime.fromisoformat(value.strip()).replace(tzinfo=zone) if value else None
    except ValueError:
        return None


def _short(text: str | None, limit: int) -> str | None:
    if not text:
        return None
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"


class SummaryService:
    def __init__(
        self,
        summaries: SummaryRepository,
        summarizer: ChatSummarizer,
        events: EventService,
        tasks: TaskService,
        courses: CourseRepository,
        accounts: AccountRepository,
        clock: Clock,
        *,
        daily_limit: int,
    ):
        self.summaries = summaries
        self.summarizer = summarizer
        self.events = events
        self.tasks = tasks
        self.courses = courses
        self.accounts = accounts
        self.clock = clock
        self.daily_limit = daily_limit

    # ---- the tab ----

    async def group(self, user: CurrentUser) -> GroupOut:
        now = self.clock.now()
        chats = await self.summaries.imports_of(user.id, now)
        summary = await self.summaries.latest_summary(user.id)
        return GroupOut(
            chats=[self._import_out(c) for c in chats],
            max_chats=MAX_CHATS,
            summary=await self._summary_out(summary, user.id) if summary else None,
            summaries_left_today=await self._left_today(user),
        )

    # ---- importing ----

    async def import_chat(
        self, user: CurrentUser, text: str, *, filename: str | None = None
    ) -> ChatImportOut:
        tz = await self._tz(user.id)
        chat = parse_chat(text, tz)
        messages = chat.messages[-MAX_MESSAGES:]
        if not messages:
            raise ValidationFailed(UNREADABLE)
        now = self.clock.now()
        new = ChatImport(
            imported_by=user.id,
            detected_format=chat.format,
            name=chat.name or name_from_filename(filename) or "",
            messages=[
                {"at": m.at.isoformat(), "author": m.author, "text": m.text} for m in messages
            ],
            message_count=len(messages),
            first_at=messages[0].at,
            last_at=messages[-1].at,
            expires_at=now + timedelta(days=KEEP_DAYS),
        )
        kept = await self.summaries.imports_of(user.id, now)
        older = [c for c in kept if _same_group(c, new)]
        if len(kept) - len(older) >= MAX_CHATS:
            raise ValidationFailed(
                f"You can keep up to {MAX_CHATS} group chats. Delete one to add another."
            )
        if older and not new.name:
            new.name = older[0].name  # "_chat.txt" says nothing: keep the name we had
        for old in older:
            await self.summaries.delete_import(old)
        row = await self.summaries.add_import(new)
        out = self._import_out(row)
        out.replaced = bool(older)
        return out

    async def delete_import(self, user: CurrentUser, import_id: UUID) -> None:
        row = await self.summaries.get_import(import_id)
        if row is None or row.imported_by != user.id:
            raise NotFound("Chat not found")
        await self.summaries.delete_import(row)

    async def purge_expired(self) -> int:
        return await self.summaries.purge_expired(self.clock.now())

    # ---- summarizing ----

    async def summarize(self, user: CurrentUser, days: int) -> SummaryOut:
        left = await self._left_today(user)
        if left is not None and left <= 0:
            raise QuotaExceeded(
                f"You've made {self.daily_limit} group summaries today, the daily limit. "
                "You can make more after midnight."
            )
        now = self.clock.now()
        chats = await self.summaries.imports_of(user.id, now)
        if not chats:
            raise Conflict("Import your group chat first.")
        tz = await self._tz(user.id)
        zone = ZoneInfo(tz)
        # The last days up to the newest message of any chat, so an export
        # from yesterday still works; every chat is read over the same days.
        until = max(c.last_at for c in chats)
        start, _ = last_n_days(until, days, tz)
        windows: list[tuple[str, list[Message]]] = []
        for c in chats:
            window = [
                Message(at, m["author"], m["text"])
                for m in c.messages
                if (at := datetime.fromisoformat(m["at"])) >= start
            ]
            if window:
                windows.append((_name(c), window))
        mine = await self._courses(user.id)

        result = await self.summarizer.summarize(
            windows,
            courses=list(mine.values()),
            tz=tz,
            now=now,
            range_from=start,
            range_to=until,
        )
        draft = result.summary
        items: list[ChatSummaryItem] = []
        for d in draft.deadlines:
            due, all_day = _when(d.date, d.time, zone)
            if not d.title.strip():
                continue
            items.append(
                ChatSummaryItem(
                    kind="deadline",
                    course_id=_course(d.course, mine),
                    text=_short(d.title, 200),
                    event_type=d.type if d.type in EVENT_TYPES else "other",
                    due_at=due,
                    all_day=all_day if due else None,
                    confidence=d.confidence if due else "low",
                    evidence=_short(d.evidence, 300),
                    message_at=_message_at(d.message_time, zone),
                )
            )
        for a in draft.action_items:
            if not a.text.strip():
                continue
            due, all_day = _when(a.date, a.time, zone)
            items.append(
                ChatSummaryItem(
                    kind="action",
                    course_id=_course(a.course, mine),
                    text=_short(a.text, 300),
                    due_at=due,
                    all_day=all_day if due else None,
                    assignee=_short(a.assignee, 100),
                    message_at=_message_at(a.message_time, zone),
                )
            )
        for n in draft.announcements:
            if not n.text.strip():
                continue
            items.append(
                ChatSummaryItem(
                    kind="announcement",
                    course_id=_course(n.course, mine),
                    text=_short(n.text, 500),
                    author=_short(n.author, 100),
                    message_at=_message_at(n.message_time, zone),
                )
            )
        for position, item in enumerate(items):
            item.position = position
            item.confidence = item.confidence or "high"

        summary = await self.summaries.add_summary(
            ChatSummary(
                created_by=user.id,
                days=days,
                range_from=start,
                range_to=until,
                message_count=sum(len(w) for _, w in windows),
                chat_count=len(windows),
                short_summary=_short(draft.short_summary, 2000) or "",
                model=result.model,
                prompt_version=result.prompt_version,
            ),
            items,
        )
        summary.created_at = summary.created_at or now
        return await self._summary_out(summary, user.id)

    # ---- each student's decisions ----

    async def accept(self, user: CurrentUser, item_id: UUID) -> AcceptOut:
        """Adds the item to the student's own planner: a dated deadline as an
        event (reminded the evening or day before), anything else as a task."""
        item, _summary = await self._item(user, item_id)
        state = await self.summaries.get_state(user.id, item_id)
        if state and state.state == "accepted" and (state.event_id or state.task_id):
            kind = "event" if state.event_id else "task"
            return AcceptOut(kind=kind, id=state.event_id or state.task_id)  # type: ignore[arg-type]
        if item.kind == "announcement":
            raise Conflict("Announcements can't be added to the planner.")

        title = (item.text or "")[:200]
        course_id = await self._still_mine(user, item.course_id)
        if item.kind == "deadline" and item.due_at is not None:
            before = 240 if item.all_day else 1440
            event = await self.events.create(
                user,
                EventIn(
                    title=title,
                    type=item.event_type or "other",
                    starts_at=item.due_at,
                    all_day=bool(item.all_day),
                    course_id=course_id,
                    notes=item.evidence,
                    reminders=[ReminderSpec(before_minutes=before)],
                ),
                source="summary",
            )
            await self.summaries.set_state(user.id, item_id, "accepted", event_id=event.id)
            return AcceptOut(kind="event", id=event.id)
        task = await self.tasks.create(
            user,
            TaskIn(
                title=title,
                due_at=item.due_at,
                all_day=bool(item.all_day) if item.due_at else False,
                course_id=course_id,
                notes=item.evidence,
                reminders=[],
            ),
            source="summary",
        )
        await self.summaries.set_state(user.id, item_id, "accepted", task_id=task.id)
        return AcceptOut(kind="task", id=task.id)

    async def dismiss(self, user: CurrentUser, item_id: UUID) -> None:
        await self._item(user, item_id)
        await self.summaries.set_state(user.id, item_id, "dismissed")

    async def restore(self, user: CurrentUser, item_id: UUID) -> None:
        """Undo a dismiss. (An accepted item's event or task stays in the
        planner; it is deleted there.)"""
        await self._item(user, item_id)
        await self.summaries.clear_state(user.id, item_id)

    # ---- helpers ----

    async def _item(self, user: CurrentUser, item_id: UUID):
        found = await self.summaries.get_item(item_id)
        if found is None:
            raise NotFound("Item not found")
        item, summary = found
        if summary.created_by != user.id:
            raise NotFound("Item not found")
        return item, summary

    async def _left_today(self, user: CurrentUser) -> int | None:
        if user.is_admin:
            return None
        tz = ZoneInfo(await self._tz(user.id))
        since = datetime.combine(self.clock.now().astimezone(tz).date(), time(), tzinfo=tz)
        return max(0, self.daily_limit - await self.summaries.made_since(user.id, since))

    async def _courses(self, user_id: UUID) -> dict[UUID, str]:
        return {c.id: c.name for c, _ in await self.courses.list_for_user(user_id)}

    async def _still_mine(self, user: CurrentUser, course_id: UUID | None) -> UUID | None:
        """The item's course, unless the student has left it since."""
        if course_id is None:
            return None
        return course_id if course_id in await self._courses(user.id) else None

    async def _tz(self, user_id: UUID) -> str:
        profile = await self.accounts.get_profile(user_id)
        return profile.timezone if profile and profile.timezone else DEFAULT_TZ

    @staticmethod
    def _import_out(row: ChatImport) -> ChatImportOut:
        return ChatImportOut(
            id=row.id,
            name=_name(row),
            app=_app(row.detected_format),  # type: ignore[arg-type]
            format=row.detected_format,
            message_count=row.message_count,
            first_at=row.first_at,
            last_at=row.last_at,
            expires_at=row.expires_at,
            created_at=row.created_at,
        )

    async def _summary_out(self, summary: ChatSummary, user_id: UUID) -> SummaryOut:
        rows = await self.summaries.items_with_state(summary.id, user_id)
        names = await self._courses(user_id)
        return SummaryOut(
            id=summary.id,
            days=summary.days,
            range_from=summary.range_from,
            range_to=summary.range_to,
            message_count=summary.message_count,
            chat_count=summary.chat_count,
            short_summary=summary.short_summary,
            created_at=summary.created_at,
            items=[_item_out(item, state, names) for item, state in rows],
        )


def _app(fmt: str) -> str:
    return "telegram" if fmt.startswith("telegram") else "whatsapp"


def _name(chat: ChatImport) -> str:
    return chat.name or (
        "Telegram group" if _app(chat.detected_format) == "telegram" else "WhatsApp group"
    )


def _same_group(old: ChatImport, new: ChatImport) -> bool:
    """A newer export of a chat the student already has: the same app, and
    the same name, or the old chat's last messages again (a WhatsApp export
    always holds the whole chat; its file name may say nothing). Messages
    are compared to the minute, so a Telegram export (with seconds) also
    replaces messages pasted from the same group."""
    if _app(old.detected_format) != _app(new.detected_format):
        return False
    if old.name and new.name and old.name.casefold() == new.name.casefold():
        return True

    def key(m: dict) -> tuple[str, str, str]:
        return m["at"][:16], m["author"], " ".join(m["text"].split())

    last = {key(m) for m in old.messages[-200:]}
    again = sum(1 for m in new.messages if key(m) in last)
    return bool(last) and again >= max(3, len(last) // 2)


def _course(name: str | None, mine: dict[UUID, str]) -> UUID | None:
    """The student's course the model named: exact, else one name inside the other."""
    if not name or not name.strip():
        return None
    wanted = name.casefold().strip()
    for cid, have in mine.items():
        if wanted == have.casefold().strip():
            return cid
    for cid, have in mine.items():
        if wanted in have.casefold() or have.casefold() in wanted:
            return cid
    return None


def _item_out(
    item: ChatSummaryItem, state: ChatSummaryItemState | None, names: dict[UUID, str]
) -> SummaryItemOut:
    course = item.course_id if item.course_id in names else None
    return SummaryItemOut(
        id=item.id,
        kind=item.kind,  # type: ignore[arg-type]
        text=item.text,
        course_id=course,
        course_name=names.get(course) if course else None,
        event_type=item.event_type,
        due_at=item.due_at,
        all_day=item.all_day,
        assignee=item.assignee,
        author=item.author,
        confidence=item.confidence,  # type: ignore[arg-type]
        evidence=item.evidence,
        message_at=item.message_at,
        state=state.state if state else None,  # type: ignore[arg-type]
        event_id=state.event_id if state else None,
        task_id=state.task_id if state else None,
    )
