"""Flashcards and spaced-repetition review (spec §6.9)."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.review import (
    FlashcardDraftIn,
    FlashcardDraftOut,
    FlashcardKeepIn,
    FlashcardKeepOut,
    FlashcardOut,
    FlashcardUpdate,
    ReviewAnswerIn,
    ReviewAnswerOut,
    ReviewCountOut,
    ReviewDueOut,
)

router = APIRouter(tags=["review"])


@router.post("/materials/{material_id}/flashcards/draft", response_model=FlashcardDraftOut)
async def draft_flashcards(
    material_id: UUID, body: FlashcardDraftIn, user: UserDep, services: ServicesDep
):
    """The AI writes cards from these slides. They are drafts until kept."""
    ranges = [(r.page_from, r.page_to) for r in body.ranges]
    return await services.reviews.draft_cards(user, material_id, ranges)


@router.post("/flashcards/keep", response_model=FlashcardKeepOut)
async def keep_flashcards(body: FlashcardKeepIn, user: UserDep, services: ServicesDep):
    return await services.reviews.keep_cards(user, body.card_ids)


@router.get("/flashcards", response_model=list[FlashcardOut])
async def list_flashcards(user: UserDep, services: ServicesDep, material_id: UUID | None = None):
    """The student's own cards (of one file, or all)."""
    return await services.reviews.my_cards(user, material_id)


@router.patch("/flashcards/{card_id}", response_model=FlashcardOut)
async def update_flashcard(
    card_id: UUID, body: FlashcardUpdate, user: UserDep, services: ServicesDep
):
    return await services.reviews.update_card(user, card_id, body)


@router.delete("/flashcards/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_flashcard(card_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.reviews.delete_card(user, card_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/review/count", response_model=ReviewCountOut)
async def review_count(user: UserDep, services: ServicesDep):
    return await services.reviews.count_due(user)


@router.get("/review/due", response_model=ReviewDueOut)
async def review_due(user: UserDep, services: ServicesDep):
    return await services.reviews.due(user)


@router.post("/review/{item_id}/answer", response_model=ReviewAnswerOut)
async def answer_review(item_id: UUID, body: ReviewAnswerIn, user: UserDep, services: ServicesDep):
    return await services.reviews.answer(user, item_id, body)
