"""PlanService (L4): study plans (spec §4.10, §6.11, F15).

A plan is made by code from the course's roadmap (its topics, their order
and estimated minutes) and the student's mastery of each topic, by the rules
in app.domain.study_planner; there is no AI. The few lines above it are
written by code too. Days are the student's (her time zone). Making the plan
again ("Regenerate from today", or after changing the minutes) keeps the
ticked items and plans the rest from that day, with the mastery as it is
then.
"""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.clock import Clock
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.db.models import StudyPlan, StudyPlanItem, Topic
from app.domain.study_planner import (
    LEARN,
    MOCK_EXAM,
    REVIEW,
    PlanDraft,
    PlanTopic,
    build_plan,
    overview_text,
    short_date,
)
from app.repositories.account_repo import AccountRepository
from app.repositories.event_repo import EventRepository
from app.repositories.plan_repo import PlanRepository
from app.repositories.topic_repo import TopicRepository
from app.schemas.plan import (
    PlanCreate,
    PlanDayOut,
    PlanItemOut,
    PlanItemUpdate,
    PlanOut,
    RegenerateRequest,
    TodayPlanOut,
    WeekMinutes,
)
from app.schemas.roadmap import RoadmapOut
from app.services.access_service import AccessService
from app.services.roadmap_service import RoadmapService

DEFAULT_TZ = "Africa/Cairo"
MAX_DAYS = 180
MOCK_TITLE = "Mock exam"

NO_TOPICS = "Upload the course's files first: the plan is made from its roadmap."
STILL_BUILDING = "The roadmap is still being made. Try again in a minute."
NO_TIME = "Give at least one day of the week some study time."
DATE_OR_EVENT = "Pick the exam from your events, or give its date."
PAST_DATE = "Pick an exam date after today."
TOO_FAR = f"Pick an exam date within the next {MAX_DAYS} days."
OTHER_COURSE = "That event is for another course."
EXAM_PAST = "That exam is today or already past: make a plan for your next one."
NOT_ACTIVE = "This plan was replaced by a newer one."


class PlanService:
    def __init__(
        self,
        *,
        plans: PlanRepository,
        roadmap: RoadmapService,
        topics: TopicRepository,
        events: EventRepository,
        accounts: AccountRepository,
        access: AccessService,
        clock: Clock,
    ):
        self.plans = plans
        self.roadmap = roadmap
        self.topics = topics
        self.events = events
        self.accounts = accounts
        self.access = access
        self.clock = clock

    async def create(self, user_id: UUID, req: PlanCreate) -> PlanOut:
        """A new plan for the course; the one it had becomes archived."""
        await self.access.get_access(user_id, req.course_id)
        tz = await self._tz(user_id)
        today = self.clock.today_for(tz)
        if (req.exam_date is None) == (req.exam_event_id is None):
            raise ValidationFailed(DATE_OR_EVENT)
        minutes = _minutes(req.minutes_by_weekday)
        if req.exam_event_id is not None:
            exam_date = await self._event_date(user_id, req.exam_event_id, req.course_id, tz)
            if exam_date <= today:
                raise ValidationFailed(EXAM_PAST)
        else:
            exam_date = req.exam_date  # type: ignore[assignment]
        _check_exam_date(exam_date, today)
        roadmap = await self.roadmap.get_roadmap(user_id, req.course_id)
        topics = _plan_topics(roadmap, [], tz)
        draft = build_plan(today, exam_date, minutes, topics)
        await self.plans.archive_active(user_id, req.course_id)
        plan = await self.plans.add(
            StudyPlan(
                user_id=user_id,
                course_id=req.course_id,
                exam_event_id=req.exam_event_id,
                exam_date=exam_date,
                minutes_by_weekday=minutes,
                status="active",
                **_summary(draft, today, exam_date, topics, roadmap),
            )
        )
        await self.plans.add_items(_rows(plan.id, draft, _names(roadmap), {}))
        return await self._out(plan, today)

    async def get_active(self, user_id: UUID, course_id: UUID) -> PlanOut | None:
        await self.access.get_access(user_id, course_id)
        plan = await self.plans.active(user_id, course_id)
        if plan is None:
            return None
        return await self._out(plan, self.clock.today_for(await self._tz(user_id)))

    async def update_item(self, user_id: UUID, item_id: UUID, req: PlanItemUpdate) -> PlanItemOut:
        """Tick or untick an item, or move it to a day from today to the day
        before the exam (after that day's other items)."""
        found = await self.plans.item_for(item_id, user_id)
        if found is None:
            raise NotFound("Plan item not found")
        item, plan = found
        if req.done is not None:
            item.done_at = self.clock.now() if req.done else None
        if req.date is not None and req.date != item.plan_date:
            today = self.clock.today_for(await self._tz(user_id))
            last = plan.exam_date - timedelta(days=1)
            if not today <= req.date <= last:
                raise ValidationFailed(f"Pick a day from today to {short_date(last)}.")
            item.plan_date = req.date
            item.position = await self.plans.next_position(plan.id, req.date)
        await self.plans.flush()
        whole_plan = await self.plans.items(plan.id)
        out = _items_out([item], await self.topics.by_ids(_topic_ids([item])), whole_plan)
        return out[0]

    async def regenerate(self, user_id: UUID, plan_id: UUID, req: RegenerateRequest) -> PlanOut:
        """Plans everything not ticked again, from `from_date` (today when
        left out), with the mastery as it is now."""
        plan = await self._plan(user_id, plan_id)
        if plan.status != "active":
            raise Conflict(NOT_ACTIVE)
        tz = await self._tz(user_id)
        today = self.clock.today_for(tz)
        minutes = plan.minutes_by_weekday
        if req.minutes_by_weekday is not None:
            minutes = _minutes(req.minutes_by_weekday)
        exam_date, exam_event_id = plan.exam_date, plan.exam_event_id
        if req.exam_date is not None:
            _check_exam_date(req.exam_date, today)
            exam_date, exam_event_id = req.exam_date, None
        elif exam_event_id is not None:
            event = await self.events.get(exam_event_id, user_id)
            if event is not None:  # the plan follows the exam if it moved
                exam_date = _local_date(event.starts_at, tz)
        if exam_date <= today:
            raise ValidationFailed(EXAM_PAST)
        start = req.from_date or today
        if start < today:
            raise ValidationFailed("Pick today or a later day to plan from.")
        if start >= exam_date:
            raise ValidationFailed(f"Pick a day before the exam on {short_date(exam_date)}.")
        items = await self.plans.items(plan.id)
        done = [i for i in items if i.done_at is not None]
        roadmap = await self.roadmap.get_roadmap(user_id, plan.course_id)
        topics = _plan_topics(roadmap, done, tz)
        used: dict[date, int] = defaultdict(int)
        for item in done:  # time spent on a day is gone from that day
            used[_local_date(item.done_at, tz)] += item.planned_minutes  # type: ignore[arg-type]
        draft = build_plan(start, exam_date, minutes, topics, used)
        await self.plans.delete_undone(plan.id)
        after: dict[date, int] = {}
        for item in done:
            after[item.plan_date] = max(after.get(item.plan_date, 0), item.position + 1)
        await self.plans.add_items(_rows(plan.id, draft, _names(roadmap), after))
        plan.exam_date, plan.exam_event_id, plan.minutes_by_weekday = (
            exam_date,
            exam_event_id,
            minutes,
        )
        for key, value in _summary(draft, start, exam_date, topics, roadmap).items():
            setattr(plan, key, value)
        await self.plans.flush()
        return await self._out(plan, today)

    async def delete(self, user_id: UUID, plan_id: UUID) -> None:
        await self.plans.delete(await self._plan(user_id, plan_id))

    async def today(self, user_id: UUID) -> list[TodayPlanOut]:
        """Today's items of each course's plan, for the home page, the
        nearest exam first."""
        today = self.clock.today_for(await self._tz(user_id))
        courses = await self.access.course_ids_for(user_id)
        out = []
        for plan, course in await self.plans.active_with_courses(user_id, courses, today):
            items = await self.plans.items(plan.id)
            behind = [i for i in items if i.done_at is None and i.plan_date < today]
            todays = [i for i in items if i.plan_date == today]
            out.append(
                TodayPlanOut(
                    plan_id=plan.id,
                    course_id=course.id,
                    course_name=course.name,
                    exam_date=plan.exam_date,
                    days_left=(plan.exam_date - today).days,
                    behind_items=len(behind),
                    items=_items_out(todays, await self.topics.by_ids(_topic_ids(todays)), items),
                )
            )
        return out

    async def _plan(self, user_id: UUID, plan_id: UUID) -> StudyPlan:
        plan = await self.plans.get(plan_id, user_id)
        if plan is None:
            raise NotFound("Study plan not found")
        return plan

    async def _event_date(self, user_id: UUID, event_id: UUID, course_id: UUID, tz: str) -> date:
        event = await self.events.get(event_id, user_id)
        if event is None:
            raise NotFound("Event not found")
        if event.course_id not in (None, course_id):
            raise ValidationFailed(OTHER_COURSE)
        return _local_date(event.starts_at, tz)

    async def _tz(self, user_id: UUID) -> str:
        profile = await self.accounts.get_profile(user_id)
        return profile.timezone if profile and profile.timezone else DEFAULT_TZ

    async def _out(self, plan: StudyPlan, today: date) -> PlanOut:
        items = await self.plans.items(plan.id)
        out = _items_out(items, await self.topics.by_ids(_topic_ids(items)))
        days: dict[date, list[PlanItemOut]] = defaultdict(list)
        for item in out:
            days[item.date].append(item)
        behind = [i for i in out if not i.done and i.date < today]
        return PlanOut(
            id=plan.id,
            course_id=plan.course_id,
            exam_date=plan.exam_date,
            exam_event_id=plan.exam_event_id,
            minutes_by_weekday=WeekMinutes(**plan.minutes_by_weekday),
            overloaded=plan.overloaded,
            coverage_pct=plan.coverage_pct,
            overview_text=plan.overview_text,
            created_at=plan.created_at,
            today=today,
            days_left=(plan.exam_date - today).days,
            total_minutes=sum(i.minutes for i in out),
            done_minutes=sum(i.minutes for i in out if i.done),
            behind_items=len(behind),
            behind_minutes=sum(i.minutes for i in behind),
            days=[
                PlanDayOut(
                    date=day,
                    minutes=sum(i.minutes for i in day_items),
                    done_minutes=sum(i.minutes for i in day_items if i.done),
                    items=day_items,
                )
                for day, day_items in days.items()
            ],
        )


def _local_date(at: datetime, tz: str) -> date:
    """The student's day for a moment (an all-day exam is stored as the
    start of its day in her time zone)."""
    return at.astimezone(ZoneInfo(tz)).date()


def _minutes(week: WeekMinutes) -> dict[str, int]:
    minutes = week.model_dump()
    if not any(minutes.values()):
        raise ValidationFailed(NO_TIME)
    return minutes


def _check_exam_date(exam_date: date, today: date) -> None:
    if exam_date <= today:
        raise ValidationFailed(PAST_DATE)
    if (exam_date - today).days > MAX_DAYS:
        raise ValidationFailed(TOO_FAR)


def _names(roadmap: RoadmapOut) -> dict[UUID, str]:
    return {t.id: t.name for t in roadmap.topics}


def _plan_topics(roadmap: RoadmapOut, done: list[StudyPlanItem], tz: str) -> list[PlanTopic]:
    """The roadmap's topics in order, with what the student already ticked
    in this plan: study minutes, the day the last sitting was done (once
    none is left), and reviews."""
    if not roadmap.topics:
        raise Conflict(STILL_BUILDING) if roadmap.building else ValidationFailed(NO_TOPICS)
    studied: Counter[UUID] = Counter()
    reviews: Counter[UUID] = Counter()
    last: dict[UUID, date] = {}
    for item in done:
        if item.topic_id is None or item.done_at is None:
            continue
        if item.item_type == LEARN:
            studied[item.topic_id] += item.planned_minutes
            day = _local_date(item.done_at, tz)
            last[item.topic_id] = max(last.get(item.topic_id, day), day)
        elif item.item_type == REVIEW:
            reviews[item.topic_id] += 1
    return [
        PlanTopic(
            key=t.id,
            est_minutes=t.est_minutes,
            mastery=t.my.mastery,
            done=t.my.done,
            studied_minutes=studied[t.id],
            studied_on=last.get(t.id),
            reviews_done=reviews[t.id],
        )
        for t in roadmap.topics
    ]


def _summary(
    draft: PlanDraft, start: date, exam_date: date, topics: list[PlanTopic], roadmap: RoadmapOut
) -> dict:
    return {
        "overloaded": draft.overloaded,
        "coverage_pct": draft.coverage_pct,
        "overview_text": overview_text(draft, start, exam_date, topics, _names(roadmap)),
    }


def _rows(
    plan_id: UUID, draft: PlanDraft, names: dict[UUID, str], after: dict[date, int]
) -> list[StudyPlanItem]:
    """The draft's items as rows; on a day that kept ticked items, after them."""
    position = dict(after)
    rows = []
    for item in draft.items:
        at = position.get(item.day, 0)
        position[item.day] = at + 1
        rows.append(
            StudyPlanItem(
                plan_id=plan_id,
                plan_date=item.day,
                item_type=item.kind,
                topic_id=item.key,
                title=MOCK_TITLE if item.key is None else names[item.key][:120],  # type: ignore[index]
                planned_minutes=item.minutes,
                position=at,
            )
        )
    return rows


def _topic_ids(items: list[StudyPlanItem]) -> list[UUID]:
    return [i.topic_id for i in items if i.topic_id is not None]


def _items_out(
    items: list[StudyPlanItem],
    topics: dict[UUID, Topic],
    whole_plan: list[StudyPlanItem] | None = None,
) -> list[PlanItemOut]:
    """Items as the page shows them: a topic studied over several sittings
    is numbered (part 2 of 3), counted over the whole plan; the reviews from
    the mock exam's day on are the light review before the exam."""
    plan = whole_plan if whole_plan is not None else items
    sittings: dict[UUID | None, list[UUID]] = defaultdict(list)
    for item in plan:
        if item.item_type == LEARN:
            sittings[item.topic_id].append(item.id)
    mock_day = min((i.plan_date for i in plan if i.item_type == MOCK_EXAM), default=None)
    out = []
    for item in items:
        topic = topics.get(item.topic_id) if item.topic_id else None
        parts = sittings.get(item.topic_id, []) if item.item_type == LEARN else []
        out.append(
            PlanItemOut(
                id=item.id,
                date=item.plan_date,
                type=item.item_type,  # type: ignore[arg-type]
                title=topic.name if topic else item.title,
                minutes=item.planned_minutes,
                done=item.done_at is not None,
                topic_id=topic.id if topic else None,
                part=parts.index(item.id) + 1 if len(parts) > 1 else None,
                parts=len(parts) if len(parts) > 1 else None,
                final=item.item_type == REVIEW
                and mock_day is not None
                and item.plan_date >= mock_day,
                material_id=topic.material_id if topic else None,
                page_from=topic.page_from if topic else None,
                page_to=topic.page_to if topic else None,
            )
        )
    return out
