"""ReviewService: flashcards and spaced-repetition review (spec §4.7–4.8).

Cards are made by the AI from slides the student picks (in the slide reader
or from a chat answer). They come back as drafts; the student keeps the good
ones, which then enter their review schedule. Quiz questions answered wrong
or partly right join the schedule by themselves, due the next day. Reviewing
makes no AI calls."""

import uuid
from datetime import timedelta
from uuid import UUID

from app.ai.generators.flashcard_generator import FlashcardGenerator
from app.core.clock import Clock
from app.core.errors import NotFound, QuotaExceeded, ValidationFailed
from app.core.types import CurrentUser
from app.db.models import Chunk, Flashcard, ReviewItem
from app.domain import srs
from app.repositories.account_repo import AccountRepository
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.course_repo import CourseRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.review_repo import ReviewRepository
from app.schemas.review import (
    FlashcardDraftOut,
    FlashcardKeepOut,
    FlashcardOut,
    FlashcardUpdate,
    ReviewAnswerIn,
    ReviewAnswerOut,
    ReviewCardOut,
    ReviewCountOut,
    ReviewDueOut,
    ReviewItemOut,
    ReviewQuestionOut,
)
from app.services.access_service import AccessService

DEFAULT_TZ = "Africa/Cairo"
CARDS_PER_SLIDE = 3
MAX_CARDS = 15
MIN_TEXT_CHARS = 40  # a slide with less text has nothing worth a card
DRAFTS_KEPT_FOR = timedelta(days=1)


class ReviewService:
    def __init__(
        self,
        *,
        reviews: ReviewRepository,
        chunks: ChunkRepository,
        materials: MaterialRepository,
        accounts: AccountRepository,
        courses: CourseRepository,
        access: AccessService,
        generator: FlashcardGenerator,
        clock: Clock,
        daily_card_batches: int,
    ):
        self.reviews = reviews
        self.chunks = chunks
        self.materials = materials
        self.accounts = accounts
        self.courses = courses
        self.access = access
        self.generator = generator
        self.clock = clock
        self.daily_card_batches = daily_card_batches

    # ---- making cards ----

    async def draft_cards(
        self, user: CurrentUser, material_id: UUID, ranges: list[tuple[int, int]]
    ) -> FlashcardDraftOut:
        material = await self.materials.get(material_id)
        if material is None or material.deleted_at is not None:
            raise NotFound("Material not found")
        await self.access.get_access(user.id, material.course_id)
        if material.status != "ready" or not material.page_count:
            raise ValidationFailed("This file is still being processed.")
        ranges = [(a, min(b, material.page_count)) for a, b in ranges if a <= material.page_count]
        if not ranges:
            raise ValidationFailed(f"This file has {material.page_count} slides.")

        now = self.clock.now()
        tz = await self._tz(user.id)
        if not user.is_admin:
            made = await self.reviews.batches_since(user.id, srs.day_start(now, tz))
            if made >= self.daily_card_batches:
                raise QuotaExceeded(
                    f"You've made flashcards {self.daily_card_batches} times today, the daily "
                    "limit. You can make more after midnight."
                )

        chunks: dict[UUID, Chunk] = {}
        for page_from, page_to in ranges:
            for c in await self.chunks.list_for_range(material_id, page_from, page_to):
                if len(c.text.strip()) >= MIN_TEXT_CHARS:
                    chunks[c.id] = c
        if not chunks:
            raise ValidationFailed("These slides have no text to make flashcards from.")
        wanted = {p for a, b in ranges for p in range(a, b + 1)}
        # Slides with text (one chunk can cover several short slides).
        slides = len(
            wanted & {p for c in chunks.values() for p in range(c.page_start, c.page_end + 1)}
        )
        first_page = min(wanted)
        batch = await self.generator.generate(
            material.file_name,
            sorted(chunks.values(), key=lambda c: c.chunk_index),
            n=min(MAX_CARDS, CARDS_PER_SLIDE * max(1, slides)),
            existing_fronts=await self.reviews.fronts(user.id, material_id),
        )

        await self.reviews.drop_drafts(user.id, older_than=now - DRAFTS_KEPT_FOR)
        batch_id = uuid.uuid4()
        cards = [
            Flashcard(
                user_id=user.id,
                course_id=material.course_id,
                material_id=material_id,
                chunk_id=draft.chunk.id,
                page=max(first_page, draft.chunk.page_start),
                card_type=draft.card_type,
                front=draft.front,
                back=draft.back,
                status="draft",
                batch_id=batch_id,
                model=batch.model,
                prompt_version=batch.prompt_version,
            )
            for draft in batch.cards
        ]
        await self.reviews.add_cards(cards)
        course = await self._course_name(material.course_id)
        return FlashcardDraftOut(
            cards=[self._card_out(c, material.file_name, course) for c in cards]
        )

    async def keep_cards(self, user: CurrentUser, card_ids: list[UUID]) -> FlashcardKeepOut:
        """The chosen drafts become the student's cards, due for a first
        review today. The other drafts of the same request are dropped."""
        cards = await self.reviews.cards_by_id(user.id, card_ids)
        if not cards:
            raise NotFound("Flashcards not found")
        today = srs.day_start(self.clock.now(), await self._tz(user.id))
        for card in cards:
            card.status = "active"
        await self.reviews.schedule_new(
            [
                {
                    "user_id": user.id,
                    "course_id": c.course_id,
                    "item_type": "flashcard",
                    "flashcard_id": c.id,
                    "due_at": today,
                }
                for c in cards
            ]
        )
        await self.reviews.drop_drafts(user.id, batch_ids=list({c.batch_id for c in cards}))
        return FlashcardKeepOut(kept=len(cards))

    async def my_cards(self, user: CurrentUser, material_id: UUID | None) -> list[FlashcardOut]:
        rows = await self.reviews.kept_cards(user.id, material_id)
        return [
            self._card_out(card, file_name, course, next_review)
            for card, file_name, course, next_review in rows
        ]

    async def update_card(
        self, user: CurrentUser, card_id: UUID, body: FlashcardUpdate
    ) -> FlashcardOut:
        card = await self.reviews.card(user.id, card_id)
        if card is None:
            raise NotFound("Flashcard not found")
        card.front, card.back = body.front.strip(), body.back.strip()
        await self.reviews.session.flush()
        material = await self.materials.get(card.material_id)
        course = await self._course_name(card.course_id)
        return self._card_out(card, material.file_name if material else "", course)

    async def delete_card(self, user: CurrentUser, card_id: UUID) -> None:
        card = await self.reviews.card(user.id, card_id)
        if card is None:
            raise NotFound("Flashcard not found")
        await self.reviews.delete_card(card)  # its schedule goes with it

    # ---- reviewing ----

    async def count_due(self, user: CurrentUser) -> ReviewCountOut:
        ids = await self._due_today(user.id)
        return ReviewCountOut(due=len(ids))

    async def due(self, user: CurrentUser) -> ReviewDueOut:
        ids = await self._due_today(user.id)
        rows = await self.reviews.items_with_content(user.id, ids[: srs.MAX_DUE_SHOWN])
        return ReviewDueOut(due=len(ids), items=[self._item_out(*row) for row in rows])

    async def answer(
        self, user: CurrentUser, item_id: UUID, body: ReviewAnswerIn
    ) -> ReviewAnswerOut:
        item = await self.reviews.item(user.id, item_id)
        if item is None:
            raise NotFound("Review item not found")
        quality = (
            srs.QUALITY[body.rating] if body.rating else srs.QUIZ_QUALITY[body.verdict or "wrong"]
        )
        now = self.clock.now()
        state = srs.schedule(
            srs.SrsState(item.ease_factor, item.interval_days, item.repetitions), quality
        )
        item.ease_factor = state.ease_factor
        item.interval_days = state.interval_days
        item.repetitions = state.repetitions
        item.due_at = srs.due_at(now, await self._tz(user.id), state.interval_days)
        item.last_quality = quality
        item.last_reviewed_at = now
        await self.reviews.record_review(item, quality, now)
        return ReviewAnswerOut(interval_days=state.interval_days, next_review=item.due_at)

    async def add_missed_question(self, user_id: UUID, question_id: UUID, course_id: UUID) -> None:
        """Called after a quiz answer that was wrong or partly right."""
        tomorrow = srs.due_at(self.clock.now(), await self._tz(user_id), 1)
        await self.reviews.reschedule_missed(user_id, question_id, course_id, tomorrow)

    # ---- helpers ----

    async def _due_today(self, user_id: UUID) -> list[UUID]:
        """Everything due now, with at most MAX_NEW_PER_DAY items seen for
        the first time today (so a big batch of new cards is spread out)."""
        now = self.clock.now()
        new_left = srs.MAX_NEW_PER_DAY - await self.reviews.first_reviews_since(
            user_id, srs.day_start(now, await self._tz(user_id))
        )
        ids = []
        for item_id, new in await self.reviews.due_ids(user_id, now):
            if new:
                if new_left <= 0:
                    continue
                new_left -= 1
            ids.append(item_id)
        return ids

    async def _course_name(self, course_id: UUID) -> str:
        course = await self.courses.get(course_id)
        return course.name if course else ""

    async def _tz(self, user_id: UUID) -> str:
        profile = await self.accounts.get_profile(user_id)
        return profile.timezone if profile and profile.timezone else DEFAULT_TZ

    @staticmethod
    def _card_out(
        card: Flashcard, file_name: str, course_name: str, next_review=None
    ) -> FlashcardOut:
        return FlashcardOut(
            id=card.id,
            material_id=card.material_id,
            file_name=file_name,
            course_name=course_name,
            page=card.page,
            card_type=card.card_type,  # type: ignore[arg-type]
            front=card.front,
            back=card.back,
            status=card.status,  # type: ignore[arg-type]
            next_review=next_review,
        )

    @staticmethod
    def _item_out(
        item: ReviewItem, card, question, file_name, material_id, page, course_name
    ) -> ReviewItemOut:
        out = ReviewItemOut(
            id=item.id,
            item_type=item.item_type,  # type: ignore[arg-type]
            course_id=item.course_id,
            course_name=course_name,
            material_id=material_id,
            file_name=file_name,
            page=page,
            new=item.last_reviewed_at is None,
        )
        if card is not None:
            out.card = ReviewCardOut(front=card.front, back=card.back, card_type=card.card_type)
        if question is not None:
            out.question = ReviewQuestionOut(
                type=question.type,
                question=question.question,
                options=question.options,
                correct_index=question.correct_index,
                correct_indexes=question.correct_indexes,
                reference_answer=question.reference_answer,
                explanation=question.explanation,
            )
        return out
