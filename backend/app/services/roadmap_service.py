"""RoadmapService (L3): the course's topics in study order, with this
student's progress and mastery on each, and their "done" marks.

The topics themselves are written in the background (app.jobs.roadmap_builder)."""

from uuid import UUID

from app.core.clock import Clock
from app.core.errors import NotFound
from app.domain.roadmap import course_totals, topic_standing
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.topic_repo import TopicRepository
from app.schemas.roadmap import MyTopicOut, RoadmapOut, TopicOut
from app.services.access_service import AccessService


class RoadmapService:
    def __init__(
        self,
        topics: TopicRepository,
        attempts: AttemptRepository,
        access: AccessService,
        clock: Clock,
    ):
        self.topics = topics
        self.attempts = attempts
        self.access = access
        self.clock = clock

    async def get_roadmap(self, user_id: UUID, course_id: UUID) -> RoadmapOut:
        await self.access.get_access(user_id, course_id)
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
            progress=progress,
            mastery=mastery,
        )

    async def files_to_organize(self, course_id: UUID) -> list[UUID]:
        """Processed files that have no topics yet."""
        return [m.id for m in await self.topics.materials_without_topics(course_id)]

    async def mark_done(self, user_id: UUID, topic_id: UUID, completed: bool) -> None:
        topic = await self.topics.get(topic_id)
        if topic is None:
            raise NotFound("Topic not found")
        try:
            await self.access.get_access(user_id, topic.course_id)
        except NotFound:
            raise NotFound("Topic not found") from None  # no hint the course exists
        await self.topics.set_done(user_id, topic_id, completed, self.clock.now())
