from app.ai.generators.question_generator import QuestionGenerator
from app.ai.prompt_registry import PromptRegistry
from tests.fakes.chunks import hit
from tests.fakes.llm import ScriptedLLM

SOURCES = [hit("Quicksort picks a pivot.", page=27), hit("Merge sort splits in half.", page=6)]

MCQ = {
    "type": "mcq",
    "question": "What does quicksort pick?",
    "options": ["A pivot", "A heap", "A hash", "A tree"],
    "correct_index": 0,
    "reference_answer": "A pivot",
    "explanation": "It partitions around a pivot.",
    "source": "C1",
}
SHORT = {
    "type": "short",
    "question": "How does merge sort divide?",
    "reference_answer": "It splits the array in half.",
    "key_points": ["splits", "in half"],
    "source": "C2",
}


async def _generate(*questions, types=("mcq", "short", "true_false"), existing=()):
    llm = ScriptedLLM({"questions": list(questions)})
    counts = {t: 2 for t in types}
    drafts = await QuestionGenerator(llm, PromptRegistry()).generate(
        SOURCES, counts, list(existing)
    )
    return drafts, llm


async def test_valid_questions_are_linked_to_their_source_chunk():
    drafts, llm = await _generate(MCQ, SHORT)
    assert [d.type for d in drafts] == ["mcq", "short"]
    assert drafts[0].chunk_id == SOURCES[0].chunk.id
    assert drafts[1].chunk_id == SOURCES[1].chunk.id
    assert drafts[0].prompt_version == "p5_questions@v2"
    system_prompt, user_prompt = (m["content"] for m in llm.calls[0])
    assert "Create exactly these questions: 2 mcq, 2 short, 2 true_false (6 in total" in (
        system_prompt
    )
    assert "[C1] file: Lecture.pdf, page: 27" in user_prompt


async def test_invalid_questions_are_dropped():
    bad = [
        {**MCQ, "options": ["A", "B", "C"]},  # 3 options
        {**MCQ, "question": "q2", "options": ["A", "A", "B", "C"]},  # duplicate option
        {**MCQ, "question": "q3", "correct_index": 4},  # index out of range
        {**MCQ, "question": "q4", "source": "C9"},  # unknown source
        {**SHORT, "question": "q5", "key_points": []},  # nothing to grade against
        {**SHORT, "question": "q6", "reference_answer": " "},
    ]
    drafts, _ = await _generate(*bad)
    assert drafts == []


async def test_type_not_requested_is_dropped():
    drafts, _ = await _generate(MCQ, SHORT, types=["short"])
    assert [d.type for d in drafts] == ["short"]


async def test_duplicates_of_existing_or_within_batch_are_dropped():
    drafts, _ = await _generate(MCQ, {**MCQ}, existing=["How does merge sort divide?"])
    assert len(drafts) == 1  # second MCQ repeats the first


async def test_true_false_options_are_normalized():
    tf = {**SHORT, "type": "true_false", "options": None, "correct_index": 1, "key_points": []}
    drafts, _ = await _generate(tf)
    assert drafts[0].options == ["True", "False"]
