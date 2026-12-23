"""The AI's side of past papers: what P11 reads is cleaned up, and what P12
writes is checked: the slot's type, a sound answer key, not the old question
reworded, and options shuffled with "All of the above" kept last."""

import random
import re
import uuid
from types import SimpleNamespace

from app.ai.generators.answer_checker import AnswerChecker, Checked
from app.ai.generators.past_paper_reader import PastPaperReader
from app.ai.generators.styled_question_generator import (
    SlotRequest,
    StyledQuestionGenerator,
    shuffle_keeping_last,
)
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import AnswerCheckBatchLLM
from app.ingestion.paper_files import JPEG, PDF, PaperFile
from app.jobs import past_papers as jobs
from tests.factories.files import make_pdf
from tests.fakes.chunks import hit
from tests.fakes.llm import ScriptedLLM

PAPER = uuid.uuid4()
SOURCES = [hit("Quicksort's worst case is O(n^2), when pivots are bad.", page=27)]
OLD = "What is the worst-case running time of quicksort on n elements?"


def _slot(kind="mcq", options=("O(n)", "O(n log n)", "O(n^2)", "O(log n)", "O(2^n)"), **kw):
    return SlotRequest(
        slot=kw.get("slot", 0),
        type=kind,
        question=kw.get("question", OLD),
        options=list(options),
        idea="worst case of quicksort",
        pattern="asks for a running time directly",
        sources=kw.get("sources", SOURCES),
        avoid=kw.get("avoid", []),
    )


def _mcq(**kw):
    return {
        "slot": "S1",
        "type": "mcq",
        "question": "When does quicksort run in O(n^2) time?",
        "options": ["Bad pivots", "Good pivots", "Sorted halves", "Small n", "All of the above"],
        "correct_index": 0,
        "explanation": "Bad pivots make unbalanced splits.",
        "source": "C1",
        **kw,
    }


async def _write(*questions, slots=None, seed=1):
    llm = ScriptedLLM({"questions": list(questions)})
    generator = StyledQuestionGenerator(llm, PromptRegistry(), rng=random.Random(seed))
    batch = await generator.generate(slots or [_slot()], ["short stems"], PAPER)
    return batch.drafts, llm, batch.rejected


async def test_a_question_like_the_old_one_is_kept_with_its_slot_and_source():
    drafts, llm, rejected = await _write(_mcq())
    [d] = drafts
    assert (d.past_paper_id, d.paper_slot, d.type) == (PAPER, 0, "mcq")
    assert d.chunk_id == SOURCES[0].chunk.id
    assert d.options[-1] == "All of the above"  # stays last when shuffled
    assert d.options[d.correct_index] == "Bad pivots" == d.reference_answer
    assert d.prompt_version == "p12_styled_questions@v2" and rejected == {}
    prompt = llm.calls[0][1]["content"]
    assert "[S1] type: mcq, options: 5, sources: C1" in prompt  # the doctor's 5 options
    assert OLD in prompt and "short stems" in llm.calls[0][0]["content"]


async def test_copies_wrong_types_and_bad_keys_are_dropped():
    copied = _mcq(question=OLD + "  ")
    asked_before = _mcq(question="When does quicksort run in O(n^2) time")
    wrong_type = _mcq(type="true_false", correct_index=1, options=["True", "False"])
    no_key = _mcq(correct_index=7)
    repeated_options = _mcq(options=["A", "a", "B", "C"])
    unknown_source = _mcq(source="C9")
    for bad in (copied, wrong_type, no_key, repeated_options, unknown_source):
        drafts, _, rejected = await _write(bad)
        assert drafts == [] and rejected == {0: [" ".join(bad["question"].split())]}, bad
    slot = _slot(avoid=["When does quicksort run in O(n^2) time?"])
    assert (await _write(asked_before, slots=[slot]))[0] == []
    # An exam question stands alone: none that points at the slides.
    for pointing in ("As presented in the lecture, when is quicksort O(n^2)?",
                     "According to the slides, when is quicksort O(n^2)?"):  # fmt: skip
        assert (await _write(_mcq(question=pointing)))[0] == []
    standing = "According to the master theorem, when is quicksort O(n^2)?"
    assert len((await _write(_mcq(question=standing)))[0]) == 1


async def test_a_slot_its_slides_dont_cover_gets_no_question_and_no_second_try():
    off_idea = {"slot": "S1", "covered": False, "question": "Something else entirely?"}
    drafts, _, rejected = await _write(off_idea)
    assert drafts == [] and rejected == {}


async def test_the_old_question_reworded_with_the_same_answer_is_dropped():
    old = _slot(options=("O(n)", "O(n log n)", "O(n^2)", "O(log n)"))
    reworded = _mcq(
        question="What is the worst-case running time of quicksort for n items?",
        options=["O(n^2)", "O(n)", "O(n log n)", "O(1)"],
        old_answers=["c) O(n^2)"],
    )
    assert (await _write(reworded, slots=[old]))[0] == []
    # The same template about another case, with another answer, is new.
    best_case = {
        **reworded,
        "question": "What is the best-case running time of quicksort on n elements?",
        "correct_index": 2,
    }
    assert len((await _write(best_case, slots=[old]))[0]) == 1
    # A fact reworded (the same truth) is the old statement again.
    tf = _slot("true_false", options=(), question="Quicksort's best case is O(n log n).")
    again = {"slot": "S1", "type": "true_false", "options": [], "source": "C1",
             "question": "The best case of quicksort runs in O(n log n).",
             "correct_index": 0, "old_answers": ["T"]}  # fmt: skip
    assert (await _write(again, slots=[tf]))[0] == []
    assert len((await _write({**again, "correct_index": 1}, slots=[tf]))[0]) == 1
    # New numbers in the same template: a new case, even with the same answer.
    master = _slot(question="Using the master theorem, T(n) = 9T(n/3) + n is:",
                   options=("Θ(n)", "Θ(n^2)", "Θ(n^3)", "Θ(n lg n)"))  # fmt: skip
    new_case = _mcq(
        question="Using the master theorem, T(n) = 8T(n/3) + n^2 is:",
        options=["Θ(n^2)", "Θ(n)", "Θ(n^3)", "Θ(n lg n)"],
        old_answers=["Θ(n^2)"],
    )
    assert len((await _write(new_case, slots=[master]))[0]) == 1
    same_case = {**new_case, "question": "By the master theorem, T(n) = 9T(n/3) + n equals:"}
    assert (await _write(same_case, slots=[master]))[0] == []


async def test_true_or_false_is_chosen_for_the_ai_at_random():
    tf = _slot("true_false", options=())
    asked = set()
    for seed in range(12):
        _, llm, _ = await _write(slots=[tf], seed=seed)
        prompt = llm.calls[0][1]["content"]
        asked |= {line.split(":")[0] for line in prompt.splitlines() if line.startswith("write a")}
    assert asked == {"write a TRUE statement", "write a FALSE statement"}


async def test_one_question_per_slot_and_each_type_checked():
    tf_slot = _slot("true_false", options=(), slot=3)
    multi_slot = _slot("multi", options=("a", "b", "c", "d"), slot=4)
    drafts, _, _ = await _write(
        _mcq(),
        _mcq(question="Another one for the same slot?"),
        {
            "slot": "S2", "type": "true_false", "question": "Quicksort is stable.",
            "options": ["Yes", "No"], "correct_index": 1, "source": "C1",
        },
        {
            "slot": "S3", "type": "multi", "question": "Which cause O(n^2)? Choose all.",
            "options": ["Bad pivots", "Sorted input with first pivot", "Random pivots", "None"],
            "correct_indexes": [0, 1], "source": "C1",
        },
        slots=[_slot(), tf_slot, multi_slot],
    )  # fmt: skip
    assert [(d.paper_slot, d.type) for d in drafts] == [(0, "mcq"), (3, "true_false"), (4, "multi")]
    assert drafts[1].options == ["True", "False"] and drafts[1].correct_index == 1
    multi = drafts[2]
    assert sorted(multi.options[i] for i in multi.correct_indexes) == [
        "Bad pivots",
        "Sorted input with first pivot",
    ]
    # A choose-all with every option right, or only one, is no choose-all.
    for right in ([0, 1, 2, 3], [2]):
        bad = {"slot": "S1", "type": "multi", "question": "Which?", "options": list("abcd"),
               "correct_indexes": right, "source": "C1"}  # fmt: skip
        assert (await _write(bad, slots=[multi_slot]))[0] == []


async def test_slots_share_the_sources_they_have_in_common():
    other = hit("Merge sort always takes O(n log n).", page=6)
    slots = [
        _slot(slot=0),
        _slot(slot=1, question="Is merge sort stable?", sources=[SOURCES[0], other]),
    ]
    _, llm, _ = await _write(slots=slots)
    prompt = llm.calls[0][1]["content"]
    assert "sources: C1\n" in prompt and "sources: C1, C2\n" in prompt
    assert prompt.count("[C1]") == 1 and prompt.count("[C2]") == 1


def test_shuffling_keeps_all_and_none_of_the_above_at_the_end():
    options = ["A", "None of the above", "B", "C", "كل ما سبق"]
    for seed in range(20):
        shuffled, right = shuffle_keeping_last(options, [2], random.Random(seed))
        assert shuffled[-2:] == ["None of the above", "كل ما سبق"]
        assert shuffled[right[0]] == "B" and sorted(shuffled) == sorted(options)


async def test_the_reading_is_cleaned_up_and_the_pages_are_attached():
    pdf = PaperFile(make_pdf([("Final", "1. Which sort is stable? a) Quick b) Merge")]), PDF, 1)
    photo = PaperFile(b"\xff\xd8\xff fake jpeg", JPEG, 1)
    llm = ScriptedLLM(
        {
            "title": "  Final Exam 2025  ",
            "duration_minutes": 9000,
            "total_marks": -5,
            "style": ["direct", " ", "uses code"] + ["more"] * 10,
            "other_questions": 2,
            "questions": [
                {
                    "number": " 1 ",
                    "type": "mcq",
                    "question": "Which sort\n is stable?",
                    "options": ["Quick", " ", "Merge"],
                    "marks": 2,
                    "idea": "",
                    "pattern": "direct",
                },
                {"type": "true_false", "question": "Heaps are trees.", "options": ["T", "F"]},
                {"type": "mcq", "question": "Unreadable options", "options": ["only one"]},
                {"type": "mcq", "question": "   ", "options": ["a", "b"]},
            ],
        }  # fmt: skip
    )
    reading = await PastPaperReader(llm, PromptRegistry()).read([pdf, photo])
    assert reading.title == "Final Exam 2025"
    assert reading.duration_minutes is None and reading.total_marks is None  # not believable
    assert reading.style == ["direct", "uses code", "more", "more", "more", "more"]
    assert [s["question"] for s in reading.slots] == [
        "Which sort is stable?",
        "Heaps are trees.",
        "Unreadable options",
    ]
    first, tf, unread = reading.slots
    assert first["options"] == ["Quick", "Merge"] and first["number"] == "1"
    assert first["idea"] == "Which sort is stable?"  # no idea given: the question
    assert tf["options"] == [] and unread["options"] == []
    assert reading.prompt_version == "p11_past_paper@v1"

    user = llm.calls[0][1]["content"]
    assert [p["type"] for p in user] == ["text", "file", "image"]
    assert user[1]["mime_type"] == PDF and user[2]["mime_type"] == JPEG
    assert "Which sort is stable?" in user[0]["text"]  # the PDF's own text, for exact wording


async def test_a_dropped_question_is_written_again_up_to_twice(monkeypatch):
    async def approve(self, drafts, sources, topics=None):
        return Checked(kept=drafts)

    monkeypatch.setattr(AnswerChecker, "check", approve)
    copy = {"questions": [_mcq(question=OLD)]}
    new = {"questions": [_mcq(question="Which pivot gives quicksort its worst case?")]}

    async def generate(*outputs, slots=(0,)):
        llm = ScriptedLLM(*outputs)
        app = SimpleNamespace(state=SimpleNamespace(llm=llm))
        drafts, failed = await jobs._generate(app, PAPER, [_slot(slot=i) for i in slots], [])
        return sorted(d.paper_slot for d in drafts), failed, llm

    first = {"questions": [_mcq(question=OLD), _mcq(slot="S2", question="Is quicksort stable?")]}
    written, failed, llm = await generate(first, copy, new, slots=(0, 1))
    assert written == [0, 1] and failed == set() and len(llm.calls) == 3
    second, third = (call[1]["content"] for call in llm.calls[1:])
    assert "[S2]" not in second and f"already asked: {OLD}" in second
    assert f"already asked: {OLD}\n" in third  # once

    # Dropped three times: no question this time, but not for want of slides.
    assert (await generate(copy, copy, copy))[:2] == ([], {0})
    # Neither when a later try gives up: the first one found the slides.
    gave_up = {"questions": [{"slot": "S1", "covered": False}]}
    assert (await generate(copy, gave_up))[:2] == ([], {0})


class _SolvesBy(ScriptedLLM):
    """The scripted writer, then a second solve that picks options by their
    text (where the shuffle put them doesn't matter)."""

    def __init__(self, written: dict, picks: dict[str, list[str]], unsound=(), off_topic=()):
        super().__init__(written)
        self.picks, self.unsound, self.off_topic = picks, set(unsound), set(off_topic)

    async def _complete_json(self, role, schema, messages):
        if schema is not AnswerCheckBatchLLM:
            return await super()._complete_json(role, schema, messages)
        self.calls.append(messages)
        found = re.findall(
            r"^\[(Q\d+)\] .*\n(?:topic: .*\n)?question: .*\noptions:\n((?:\d+\. .*\n?)+)",
            messages[1]["content"],
            re.MULTILINE,
        )
        checks = []
        for label, options in found:
            if label in self.picks:
                texts = [line.split(". ", 1)[1] for line in options.strip().splitlines()]
                picked = [texts.index(t) for t in self.picks[label]]
                checks.append(
                    {
                        "id": label,
                        "answer_indexes": picked,
                        "sound": label not in self.unsound,
                        "on_topic": label not in self.off_topic,
                    }
                )
        return {"checks": checks}


async def test_each_new_question_is_solved_again_without_its_key():
    tf = _slot("true_false", options=(), slot=1)
    written = {
        "questions": [
            _mcq(explanation="Bad pivots make unbalanced splits."),
            {"slot": "S2", "type": "true_false", "question": "Quicksort is stable.",
             "correct_index": 1, "source": "C1"},
        ]
    }  # fmt: skip

    async def run(picks, unsound=(), off_topic=()):
        llm = _SolvesBy(written, picks, unsound, off_topic)
        checker = AnswerChecker(llm, PromptRegistry())
        generator = StyledQuestionGenerator(llm, PromptRegistry(), checker=checker)
        return await generator.generate([_slot(), tf], [], PAPER), llm

    batch, llm = await run({"Q1": ["Bad pivots"], "Q2": ["False"]})
    assert [d.paper_slot for d in batch.drafts] == [0, 1] and batch.rejected == {}
    check = llm.calls[1][1]["content"]
    assert "[Q1] one correct option, source: C1" in check and "[Q2] true or false" in check
    assert "0. True\n1. False" in check
    assert f"topic: worst case of quicksort (the old question: {OLD})" in check
    assert "unbalanced" not in check and "correct_index" not in check  # no key, no explanation

    # Another answer, an unsound question or no check at all: written again.
    for picks, unsound in (
        ({"Q1": ["Bad pivots"], "Q2": ["True"]}, ()),
        ({"Q1": ["Bad pivots"], "Q2": ["False"]}, ("Q2",)),
        ({"Q1": ["Bad pivots"]}, ()),
    ):
        batch, _ = await run(picks, unsound)
        assert [d.paper_slot for d in batch.drafts] == [0]
        assert batch.rejected == {1: ["Quicksort is stable."]}

    # Off the old question's topic: its slides lacked the idea, so the AI
    # wrote about something else. Left out like an idea not in the files.
    batch, _ = await run({"Q1": ["Bad pivots"], "Q2": ["False"]}, off_topic=("Q2",))
    assert [d.paper_slot for d in batch.drafts] == [0] and batch.rejected == {}
