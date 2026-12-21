"""Flashcards and the review schedule. Every query is limited to one student:
cards and schedules are never shared."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, delete, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from app.db.models import Chunk, Course, Flashcard, Material, Question, ReviewItem, ReviewLog
from app.repositories.base import BaseRepository


class ReviewRepository(BaseRepository):
    # ---- cards ----

    async def add_cards(self, cards: Sequence[Flashcard]) -> None:
        self.session.add_all(cards)
        await self.session.flush()

    async def batches_since(self, user_id: UUID, since: datetime) -> int:
        """ "Make cards" requests since then (what the daily limit counts)."""
        query = select(func.count(func.distinct(Flashcard.batch_id))).where(
            Flashcard.user_id == user_id, Flashcard.created_at >= since
        )
        return (await self.session.execute(query)).scalar_one()

    async def fronts(self, user_id: UUID, material_id: UUID) -> list[str]:
        """The student's kept cards on this file, newest first (no repeats)."""
        rows = await self.session.execute(
            select(Flashcard.front)
            .where(
                Flashcard.user_id == user_id,
                Flashcard.material_id == material_id,
                Flashcard.status == "active",
            )
            .order_by(Flashcard.created_at.desc())
        )
        return list(rows.scalars())

    async def card(self, user_id: UUID, card_id: UUID) -> Flashcard | None:
        return await self._one_or_none(
            select(Flashcard).where(Flashcard.id == card_id, Flashcard.user_id == user_id)
        )

    async def cards_by_id(self, user_id: UUID, card_ids: Sequence[UUID]) -> list[Flashcard]:
        rows = await self.session.execute(
            select(Flashcard).where(Flashcard.user_id == user_id, Flashcard.id.in_(card_ids))
        )
        return list(rows.scalars())

    async def drop_drafts(
        self, user_id: UUID, *, batch_ids: Sequence[UUID] = (), older_than: datetime | None = None
    ) -> None:
        """Drafts not kept: those of finished batches, or ones left behind."""
        conditions = []
        if batch_ids:
            conditions.append(Flashcard.batch_id.in_(batch_ids))
        if older_than is not None:
            conditions.append(Flashcard.created_at < older_than)
        if not conditions:
            return
        await self.session.execute(
            delete(Flashcard).where(
                Flashcard.user_id == user_id, Flashcard.status == "draft", or_(*conditions)
            )
        )

    async def kept_cards(
        self, user_id: UUID, material_id: UUID | None = None
    ) -> list[tuple[Flashcard, str, str, datetime | None]]:
        """(card, file name, course name, next review) for the student's cards."""
        query = (
            select(Flashcard, Material.file_name, Course.name, ReviewItem.due_at)
            .join(Material, Material.id == Flashcard.material_id)
            .join(Course, Course.id == Flashcard.course_id)
            .outerjoin(
                ReviewItem,
                and_(ReviewItem.flashcard_id == Flashcard.id, ReviewItem.user_id == user_id),
            )
            .where(
                Flashcard.user_id == user_id,
                Flashcard.status == "active",
                Material.deleted_at.is_(None),
            )
            .order_by(Course.name, Material.file_name, Flashcard.page, Flashcard.created_at)
        )
        if material_id is not None:
            query = query.where(Flashcard.material_id == material_id)
        rows = await self.session.execute(query)
        return [tuple(r) for r in rows.all()]  # type: ignore[misc]

    async def delete_card(self, card: Flashcard) -> None:
        await self.session.delete(card)
        await self.session.flush()

    # ---- the schedule ----

    async def schedule_new(self, items: Sequence[dict]) -> None:
        """Adds items; one already scheduled stays as it is."""
        if not items:
            return
        statement = insert(ReviewItem).values(list(items)).on_conflict_do_nothing()
        await self.session.execute(statement)

    async def reschedule_missed(
        self, user_id: UUID, question_id: UUID, course_id: UUID, due_at: datetime
    ) -> None:
        """A quiz question answered wrong: (again) due on that day, from the start."""
        statement = insert(ReviewItem).values(
            user_id=user_id,
            course_id=course_id,
            item_type="question",
            question_id=question_id,
            due_at=due_at,
        )
        await self.session.execute(
            statement.on_conflict_do_update(
                constraint="uq_review_items_user_question",
                set_={
                    "due_at": func.least(ReviewItem.due_at, statement.excluded.due_at),
                    "repetitions": 0,
                    "interval_days": 0,
                    "suspended": False,
                },
            )
        )

    def _due(self, user_id: UUID, now: datetime):
        live_card = or_(
            ReviewItem.flashcard_id.is_(None),
            exists().where(Flashcard.id == ReviewItem.flashcard_id, Flashcard.status == "active"),
        )
        live_question = or_(
            ReviewItem.question_id.is_(None),
            exists().where(Question.id == ReviewItem.question_id, Question.status == "active"),
        )
        return and_(
            ReviewItem.user_id == user_id,
            ReviewItem.due_at <= now,
            ReviewItem.suspended.is_(False),
            live_card,
            live_question,
        )

    async def due_ids(self, user_id: UUID, now: datetime) -> list[tuple[UUID, bool]]:
        """(item, never reviewed yet) for everything due, oldest due first."""
        rows = await self.session.execute(
            select(ReviewItem.id, ReviewItem.last_reviewed_at.is_(None))
            .where(self._due(user_id, now))
            .order_by(ReviewItem.due_at, ReviewItem.created_at)
        )
        return [(r[0], bool(r[1])) for r in rows.all()]

    async def first_reviews_since(self, user_id: UUID, since: datetime) -> int:
        """Items seen for the first time since then (the new-per-day limit)."""
        earlier = aliased(ReviewLog)
        query = select(func.count(func.distinct(ReviewLog.review_item_id))).where(
            ReviewLog.user_id == user_id,
            ReviewLog.reviewed_at >= since,
            ~exists().where(
                earlier.review_item_id == ReviewLog.review_item_id, earlier.reviewed_at < since
            ),
        )
        return (await self.session.execute(query)).scalar_one()

    async def items_with_content(self, user_id: UUID, item_ids: Sequence[UUID]) -> list[tuple]:
        """(item, card, question, file name, material id, page, course name) in the given order."""
        if not item_ids:
            return []
        card_chunk = aliased(Chunk)
        question_chunk = aliased(Chunk)
        material = aliased(Material)
        rows = await self.session.execute(
            select(
                ReviewItem,
                Flashcard,
                Question,
                material.file_name,
                material.id,
                func.coalesce(Flashcard.page, question_chunk.page_start),
                Course.name,
            )
            .outerjoin(Flashcard, Flashcard.id == ReviewItem.flashcard_id)
            .outerjoin(Question, Question.id == ReviewItem.question_id)
            .outerjoin(card_chunk, card_chunk.id == Flashcard.chunk_id)
            .outerjoin(question_chunk, question_chunk.id == Question.chunk_id)
            .outerjoin(
                material,
                material.id == func.coalesce(Flashcard.material_id, question_chunk.material_id),
            )
            .join(Course, Course.id == ReviewItem.course_id)
            .where(ReviewItem.user_id == user_id, ReviewItem.id.in_(item_ids))
        )
        found = {r[0].id: tuple(r) for r in rows.all()}
        return [found[i] for i in item_ids if i in found]

    async def item(self, user_id: UUID, item_id: UUID) -> ReviewItem | None:
        return await self._one_or_none(
            select(ReviewItem).where(ReviewItem.id == item_id, ReviewItem.user_id == user_id)
        )

    async def record_review(self, item: ReviewItem, quality: int, at: datetime) -> None:
        self.session.add(
            ReviewLog(
                review_item_id=item.id,
                user_id=item.user_id,
                quality=quality,
                interval_days=item.interval_days,
                reviewed_at=at,
            )
        )
        await self.session.flush()
