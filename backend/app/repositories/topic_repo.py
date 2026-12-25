"""TopicRepository: the roadmap's topics, the outline they are made from,
and each student's "done" marks."""

import uuid
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, exists, select
from sqlalchemy.dialects.postgresql import insert

from app.db.models import Chunk, Material, Topic, UserTopicProgress
from app.domain.roadmap import OutlinePage, TopicPlan
from app.repositories.base import BaseRepository

QUIZZABLE_TOKENS = 20  # less is a title or a picture: nothing to ask about
FIRST_LINE_WORDS = 3


def _first_line(text: str, title: str | None) -> str:
    """The first line with a few words that isn't the title itself."""
    for line in text.splitlines():
        line = " ".join(line.split())
        if len(line.split()) >= FIRST_LINE_WORDS and line != (title or "").strip():
            return line
    return ""


def _live_material(course_id: UUID | None = None):
    conditions = [Material.deleted_at.is_(None), Material.status == "ready"]
    if course_id is not None:
        conditions.append(Material.course_id == course_id)
    return conditions


class TopicRepository(BaseRepository):
    async def outline(self, material_id: UUID) -> list[OutlinePage]:
        """One line per outline entry (a slide, or short slides kept together)."""
        rows = await self.session.execute(
            select(Chunk)
            .where(Chunk.material_id == material_id, Chunk.source_kind == "body")
            .order_by(Chunk.chunk_index)
        )
        pages: dict[int, OutlinePage] = {}
        for chunk in rows.scalars():
            seen = pages.get(chunk.page_start)
            if seen is None:  # a long slide split in parts: its first part names it
                pages[chunk.page_start] = OutlinePage(
                    page=chunk.page_start,
                    title=chunk.title
                    or (f"{chunk.section_title} (cont.)" if chunk.section_title else None),
                    first_line=_first_line(chunk.text, chunk.title),
                    quizzable=chunk.token_count >= QUIZZABLE_TOKENS,
                    page_end=chunk.page_end,
                )
            elif not seen.quizzable and chunk.token_count >= QUIZZABLE_TOKENS:
                pages[chunk.page_start] = OutlinePage(
                    seen.page, seen.title, seen.first_line, True, max(seen.last, chunk.page_end)
                )
        return [pages[p] for p in sorted(pages)]

    async def quizzable_pages(self, course_id: UUID) -> dict[UUID, set[int]]:
        """Per file: the slides with enough text to be asked about."""
        rows = await self.session.execute(
            select(Chunk.material_id, Chunk.page_start)
            .join(Material, Material.id == Chunk.material_id)
            .where(
                *_live_material(course_id),
                Chunk.source_kind == "body",
                Chunk.token_count >= QUIZZABLE_TOKENS,
            )
            .distinct()
        )
        out: dict[UUID, set[int]] = {}
        for material_id, page in rows.all():
            out.setdefault(material_id, set()).add(page)
        return out

    async def materials_without_topics(self, course_id: UUID) -> list[Material]:
        rows = await self.session.execute(
            select(Material)
            .where(
                *_live_material(course_id),
                ~exists().where(Topic.material_id == Material.id),
            )
            .order_by(Material.created_at)
        )
        return list(rows.scalars())

    async def list_for_course(self, course_id: UUID) -> list[tuple[Topic, str]]:
        """The roadmap in order (order_index counts across the course)."""
        rows = await self.session.execute(
            select(Topic, Material.file_name)
            .join(Material, Material.id == Topic.material_id)
            .where(*_live_material(course_id))
            .order_by(Topic.order_index, Material.created_at, Topic.page_from)
        )
        return [(topic, name) for topic, name in rows.all()]

    async def topics_in_order(self, course_id: UUID) -> list[Topic]:
        return [topic for topic, _ in await self.list_for_course(course_id)]

    async def renumber(self, ordered: Sequence[Topic]) -> None:
        """order_index 0, 1, 2… in this order."""
        for position, topic in enumerate(ordered):
            if topic.order_index != position:
                topic.order_index = position
        await self.session.flush()

    async def file_topics(self, material_id: UUID) -> list[Topic]:
        """One file's topics in slide order."""
        rows = await self.session.execute(
            select(Topic).where(Topic.material_id == material_id).order_by(Topic.page_from)
        )
        return list(rows.scalars())

    async def flush(self) -> None:
        await self.session.flush()

    async def add(self, topic: Topic) -> Topic:
        self.session.add(topic)
        await self.session.flush()
        return topic

    async def remove(self, topic: Topic) -> None:
        """Deletes a topic; others that built on it no longer list it."""
        await self.session.delete(topic)
        await self.session.flush()
        await self.replace_prereq(topic.course_id, topic.id, None)

    async def replace_prereq(self, course_id: UUID, old: UUID, new: UUID | None) -> None:
        rows = await self.session.execute(
            select(Topic).where(
                Topic.course_id == course_id, Topic.prereq_topic_ids.contains([old])
            )
        )
        for topic in rows.scalars():
            ids = [new if i == old else i for i in topic.prereq_topic_ids]
            topic.prereq_topic_ids = list(dict.fromkeys(i for i in ids if i and i != topic.id))
        await self.session.flush()

    async def get(self, topic_id: UUID) -> Topic | None:
        return await self._one_or_none(
            select(Topic)
            .join(Material, Material.id == Topic.material_id)
            .where(Topic.id == topic_id, *_live_material())
        )

    async def by_ids(self, topic_ids: Sequence[UUID]) -> dict[UUID, Topic]:
        """The topics that still exist, in files that are not deleted."""
        if not topic_ids:
            return {}
        rows = await self.session.execute(
            select(Topic)
            .join(Material, Material.id == Topic.material_id)
            .where(Topic.id.in_(set(topic_ids)), *_live_material())
        )
        return {topic.id: topic for topic in rows.scalars()}

    async def replace_for_material(
        self,
        course_id: UUID,
        material_id: UUID,
        topics: Sequence[TopicPlan],
        model: str | None,
        prompt_version: str | None,
    ) -> list[Topic]:
        """Swaps all of a file's topics for new ones, in one transaction. They
        take the place of the old ones in the roadmap; a new file's go last."""
        current = await self.topics_in_order(course_id)
        old_positions = [i for i, t in enumerate(current) if t.material_id == material_id]
        at = old_positions[0] if old_positions else len(current)
        await self.session.execute(delete(Topic).where(Topic.material_id == material_id))
        await self.session.flush()
        ids = [uuid.uuid4() for _ in topics]
        rows = [
            Topic(
                id=ids[i],
                course_id=course_id,
                material_id=material_id,
                order_index=i,
                name=t.name,
                summary=t.summary,
                page_from=t.page_from,
                page_to=t.page_to,
                prereq_topic_ids=[ids[j] for j in t.prereqs],
                est_minutes=t.est_minutes,
                origin="llm",
                model=model,
                prompt_version=prompt_version,
            )
            for i, t in enumerate(topics)
        ]
        self.session.add_all(rows)
        kept = [t for t in current if t.material_id != material_id]
        before = sum(1 for i, t in enumerate(current) if t.material_id != material_id and i < at)
        await self.renumber(kept[:before] + rows + kept[before:])
        return rows

    async def done_ids(self, user_id: UUID, topic_ids: Sequence[UUID]) -> set[UUID]:
        if not topic_ids:
            return set()
        rows = await self.session.execute(
            select(UserTopicProgress.topic_id).where(
                UserTopicProgress.user_id == user_id,
                UserTopicProgress.topic_id.in_(topic_ids),
            )
        )
        return set(rows.scalars())

    async def set_done(self, user_id: UUID, topic_id: UUID, done: bool, at: datetime) -> None:
        if done:
            await self.session.execute(
                insert(UserTopicProgress)
                .values(user_id=user_id, topic_id=topic_id, completed_at=at)
                .on_conflict_do_nothing()
            )
        else:
            await self.session.execute(
                delete(UserTopicProgress).where(
                    UserTopicProgress.user_id == user_id, UserTopicProgress.topic_id == topic_id
                )
            )
