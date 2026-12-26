"""GradingService (L1): the one grading path for quizzes (and later exams
and reviews), so the rules live in exactly one place."""

from app.ai.generators.answer_grader import AnswerGrader
from app.core.types import GradeOutcome
from app.db.models import Chunk, Question
from app.domain.scoring import is_blank_answer, score_choice, score_multi, verdict_to_score


class GradingService:
    def __init__(self, grader: AnswerGrader):
        self.grader = grader

    async def grade(
        self,
        question: Question,
        *,
        selected_index: int | None,
        selected_indexes: list[int] | None = None,
        answer_text: str | None,
        source: Chunk | None,
        source_label: str,
    ) -> GradeOutcome:
        # Choice questions: plain code, no AI.
        if question.type in ("mcq", "true_false"):
            verdict, score = score_choice(selected_index, question.correct_index)
            correct = question.options[question.correct_index]
            prefix = (
                "Correct." if verdict == "correct" else f"Not quite: the answer is {correct!r}."
            )
            explanation = f"{prefix} {question.explanation}".strip()
            return GradeOutcome(verdict, score, explanation, [], [], graded_by="code")

        if question.type == "multi":
            verdict, score = score_multi(selected_indexes, question.correct_indexes)
            right = ", ".join(repr(question.options[i]) for i in question.correct_indexes)
            prefix = {
                "correct": "Correct.",
                "partially_correct": f"Partly right: the right answers are {right}.",
                "wrong": f"Not quite: the right answers are {right}.",
            }[verdict]
            explanation = f"{prefix} {question.explanation}".strip()
            return GradeOutcome(verdict, score, explanation, [], [], graded_by="code")

        # Blank or "I don't know": 0 without calling the LLM.
        if is_blank_answer(answer_text):
            return GradeOutcome(
                "wrong",
                0.0,
                f"No answer given. The expected idea: {question.reference_answer}",
                [],
                list(question.key_points),
                graded_by="code",
            )

        # Short answer: the LLM gives a verdict, code decides the number.
        grade = await self.grader.grade(
            question=question.question,
            reference_answer=question.reference_answer,
            key_points=list(question.key_points),
            student_answer=answer_text or "",
            source_text=source.text if source else question.reference_answer,
            source_label=source_label,
            course_id=getattr(
                question, "course_id", None
            ),  # for the usage log; exam copies have none
        )
        return GradeOutcome(
            grade.verdict,
            verdict_to_score(grade.verdict, grade.score_hint),
            grade.explanation,
            grade.matched_key_points,
            grade.missing_key_points,
            graded_by="llm",
        )
