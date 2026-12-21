"""RoadmapService (L3): the course's topics in study order, with this
student's progress and mastery on each, and their "done" marks.

The topics themselves are written in the background (app.jobs.roadmap_builder)."""

from uuid import UUID

from app.core.clock import Clock
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.db.models import Topic
from app.domain.roadmap import course_totals, topic_standing
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.topic_repo import TopicRepository
from app.schemas.roadmap import (
    MyTopicOut,
    RoadmapOrderUpdate,
    RoadmapOut,
    TopicMerge,
    TopicOut,
    TopicSplit,
    TopicUpdate,
)
from app.services.access_service import AccessService


class RoadmapService:
    def __init__(
        self,
        topics: TopicRepository,
        attempts: AttemptRepository,
        materials: MaterialRepository,
        access: AccessService,
        clock: Clock,
    ):
        self.topics = topics
        self.attempts = attempts
        self.materials = materials
        self.access = access
        self.clock = clock

    async def get_roadmap(self, user_id: UUID, course_id: UUID) -> RoadmapOut:
        access = await self.access.get_access(user_id, course_id)
        rows = await self.topics.list_for_course(course_id)
        slides = await self.topics.quizzable_pages(course_id)
        latest = await self.attempts.latest_per_question(user_id, course_id)
        done = await self.topics.done_ids(user_id, [t.id for t, _ in rows])
        pending = await self.topics.materials_without_topics(course_id)

        out, standings = [], []
        for position, (topic, file_name) in enumerate(rows, start=1):
            in_topic = {
                p
                for p in slides.get(topic.material_id, set())
                if topic.page_from <= p <= topic.page_to
            }
            answers = [
                (a.page, a.score)
                for a in latest
                if a.material_id == topic.material_id
                and a.page is not None
                and topic.page_from <= a.page <= topic.page_to
            ]
            standing = topic_standing(in_topic, answers, topic.id in done)
            standings.append(standing)
            out.append(
                TopicOut(
                    id=topic.id,
                    name=topic.name,
                    summary=topic.summary,
                    position=position,
                    material_id=topic.material_id,
                    file_name=file_name,
                    page_from=topic.page_from,
                    page_to=topic.page_to,
                    prereqs=topic.prereq_topic_ids,
                    est_minutes=topic.est_minutes,
                    my=MyTopicOut(
                        done=topic.id in done,
                        progress=standing.progress,
                        mastery=standing.mastery,
                        answered=standing.answered,
                    ),
                )
            )
        progress, mastery = course_totals(standings)
        return RoadmapOut(
            course_id=course_id,
            topics=out,
            building=bool(pending),
            can_edit=access.is_admin,
            progress=progress,
            mastery=mastery,
        )

    async def files_to_organize(self, course_id: UUID) -> list[UUID]:
        """Processed files that have no topics yet."""
        return [m.id for m in await self.topics.materials_without_topics(course_id)]

    async def mark_done(self, user_id: UUID, topic_id: UUID, completed: bool) -> None:
        await self._topic(user_id, topic_id)
        await self.topics.set_done(user_id, topic_id, completed, self.clock.now())

    # Admin edits. Topics stay runs of consecutive slides within one file, so
    # merging and splitting work on neighbours in the same file.

    async def update_topic(self, user_id: UUID, topic_id: UUID, req: TopicUpdate) -> None:
        topic = await self._topic(user_id, topic_id, admin=True)
        if req.name is not None:
            topic.name = req.name
        if req.summary is not None:
            topic.summary = req.summary
        topic.origin = "admin"
        await self.topics.flush()

    async def reorder(self, user_id: UUID, course_id: UUID, req: RoadmapOrderUpdate) -> None:
        await self.access.require_admin(user_id, course_id)
        topics = {t.id: t for t in await self.topics.topics_in_order(course_id)}
        if len(req.topic_ids) != len(topics) or set(req.topic_ids) != set(topics):
            raise ValidationFailed("Send every topic of the course once, in the new order.")
        await self.topics.renumber([topics[i] for i in req.topic_ids])

    async def merge(self, user_id: UUID, topic_id: UUID, req: TopicMerge) -> None:
        """The earlier topic (by slide) takes in the later one and keeps its name."""
        topic = await self._topic(user_id, topic_id, admin=True)
        other = await self.topics.get(req.with_topic_id)
        if other is None or other.material_id != topic.material_id or other.id == topic.id:
            raise ValidationFailed("Pick a topic from the same file to merge with.")
        in_file = [t.id for t in await self.topics.file_topics(topic.material_id)]
        if abs(in_file.index(topic.id) - in_file.index(other.id)) != 1:
            raise ValidationFailed("Only topics next to each other can be merged.")
        first, second = sorted((topic, other), key=lambda t: t.page_from)
        first.page_from = min(first.page_from, second.page_from)
        first.page_to = max(first.page_to, second.page_to)
        first.est_minutes += second.est_minutes
        first.prereq_topic_ids = [i for i in first.prereq_topic_ids if i != second.id]
        first.origin = "admin"
        # Kept where the earlier one in the roadmap was.
        order = await self.topics.topics_in_order(topic.course_id)
        survivor_at = min(order.index(first), order.index(second))
        order = [t for t in order if t.id != second.id]
        order.remove(first)
        order.insert(survivor_at, first)
        # Topics that built on the later one now build on the merged one.
        await self.topics.replace_prereq(first.course_id, second.id, first.id)
        await self.topics.remove(second)
        await self.topics.renumber(order)

    async def split(self, user_id: UUID, topic_id: UUID, req: TopicSplit) -> None:
        """Slides from at_page on become a new topic, right after this one."""
        topic = await self._topic(user_id, topic_id, admin=True)
        starts = [
            p.page
            for p in await self.topics.outline(topic.material_id)
            if topic.page_from <= p.page <= topic.page_to
        ]
        if req.at_page not in starts or req.at_page == topic.page_from:
            raise ValidationFailed(
                f"Pick a slide after {topic.page_from} where a new part starts"
                f" (up to {topic.page_to})."
            )
        share = sum(1 for p in starts if p >= req.at_page) / len(starts)
        moved = max(1, round(topic.est_minutes * share))
        new = Topic(
            course_id=topic.course_id,
            material_id=topic.material_id,
            order_index=topic.order_index + 1,
            name=req.name,
            summary="",
            page_from=req.at_page,
            page_to=topic.page_to,
            prereq_topic_ids=[topic.id],
            est_minutes=moved,
            origin="admin",
        )
        topic.page_to = req.at_page - 1
        topic.est_minutes = max(1, topic.est_minutes - moved)
        topic.origin = "admin"
        order = await self.topics.topics_in_order(topic.course_id)
        await self.topics.add(new)
        order.insert(order.index(topic) + 1, new)
        await self.topics.renumber(order)

    async def delete_topic(self, user_id: UUID, topic_id: UUID) -> None:
        topic = await self._topic(user_id, topic_id, admin=True)
        if len(await self.topics.file_topics(topic.material_id)) == 1:
            raise Conflict("This is the only topic of its file. Rename it, or merge it, instead.")
        course_id = topic.course_id
        await self.topics.remove(topic)
        await self.topics.renumber(await self.topics.topics_in_order(course_id))

    async def files_to_rebuild(
        self, user_id: UUID, course_id: UUID, material_ids: list[UUID] | None
    ) -> list[UUID]:
        """Admin: the processed files of the course to organize again."""
        await self.access.require_admin(user_id, course_id)
        ready = [m.id for m in await self.materials.list_for_course(course_id, status="ready")]
        if material_ids is None:
            return ready
        unknown = set(material_ids) - set(ready)
        if unknown:
            raise ValidationFailed("Some of those files are not ready files of this course.")
        return [m for m in ready if m in set(material_ids)]

    async def _topic(self, user_id: UUID, topic_id: UUID, admin: bool = False) -> Topic:
        """The topic, if the user may see it (and edit it, with admin)."""
        topic = await self.topics.get(topic_id)
        if topic is None:
            raise NotFound("Topic not found")
        try:
            access = await self.access.get_access(user_id, topic.course_id)
        except NotFound:
            raise NotFound("Topic not found") from None  # no hint the course exists
        if admin and not access.is_admin:
            await self.access.require_admin(user_id, topic.course_id)  # raises Forbidden
        return topic
