"""How QuizService fills the question bank for big quizzes."""

import uuid
from collections import Counter
from types import SimpleNamespace

from app.core.types import QuestionDraft
from app.services import quiz_service
from app.services.quiz_service import QuizService, _take


def _chunk(page: int, tokens: int = 100):
    return SimpleNamespace(id=uuid.uuid4(), page_start=page, token_count=tokens)


def _draft(chunk, n: int, kind: str = "mcq") -> QuestionDraft:
    return QuestionDraft(
        chunk_id=chunk.id, type=kind, difficulty="medium", question=f"Q{n}?",
        options=["a", "b", "c", "d"], correct_index=0, reference_answer="a",
        key_points=[], explanation="", model="fake", prompt_version="p5@v4",
    )  # fmt: skip


class ShortGenerator:
    """Writes fewer questions than asked on its first call, then all of them."""

    def __init__(self):
        self.calls: list[dict] = []
        self.serial = 0

    async def generate(self, sources, counts, existing):
        self.calls.append(dict(counts))
        n = sum(counts.values()) // 2 if len(self.calls) == 1 else sum(counts.values())
        drafts = []
        for _ in range(n):
            self.serial += 1
            drafts.append(_draft(sources[0].chunk, self.serial))
        return drafts


class Bank:
    def __init__(self):
        self.saved: list[QuestionDraft] = []

    async def existing_texts(self, chunk_ids):
        return []

    async def insert_many(self, course_id, drafts):
        self.saved += drafts


def _service(generator, bank) -> QuizService:
    return QuizService(
        quizzes=None, questions=bank, attempts=None, materials=None, chunks=None,
        access=None, grading=None, generator=generator, clock=None,
    )  # fmt: skip


async def test_short_calls_are_topped_up():
    generator, bank = ShortGenerator(), Bank()
    material = SimpleNamespace(course_id=uuid.uuid4(), file_name="L.pdf")
    await _service(generator, bank)._ensure_supply(material, [_chunk(1)], Counter({"mcq": 25}))
    assert len(bank.saved) == 25
    # 10 asked, 5 came back; then the remaining 20 in calls of at most 10.
    assert generator.calls == [{"mcq": 10}, {"mcq": 10}, {"mcq": 10}]


async def test_windows_split_the_file_by_text_budget(monkeypatch):
    monkeypatch.setattr(quiz_service, "GENERATION_TOKEN_BUDGET", 250)
    windows = QuizService._windows([_chunk(p) for p in range(1, 6)])
    assert [[c.page_start for c in w] for w in windows] == [[1, 2], [3, 4], [5]]
    assert QuizService._windows([]) == []


def test_take_spreads_types_and_respects_the_limit():
    assert _take(Counter({"mcq": 25}), 10) == Counter({"mcq": 10})
    assert _take(Counter({"mcq": 2, "short": 5}), 4) == Counter({"mcq": 2, "short": 2})
    assert _take(Counter({"mcq": -1}), 10) == Counter()


def test_a_big_quiz_cuts_a_small_file_into_more_windows():
    chunks = [_chunk(p, tokens=100) for p in range(1, 21)]  # 2,000 tokens: one window
    assert len(QuizService._windows(chunks)) == 1
    windows = QuizService._windows(chunks, questions=40)  # ~10 questions per window
    assert len(windows) == 4
    assert [c.page_start for w in windows for c in w] == list(range(1, 21))  # all, in order
    assert len(QuizService._windows(chunks[:2], questions=40)) == 2  # never more than slides
