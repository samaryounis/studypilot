"""What the model must return (kept apart from API schemas, which describe
what the browser sees)."""

from typing import Literal

from pydantic import BaseModel, Field


class GroundedAnswerLLM(BaseModel):
    status: Literal["answered", "partial", "not_found"]
    answer: str = ""
    used_sources: list[str] = Field(default_factory=list)
    missing_info: str | None = None


class ConversationLLM(BaseModel):
    """P7: is a message that matched no slides small talk (answer it) or a
    question the slides can't answer (fixed not-found message)?"""

    kind: Literal["small_talk", "course_question"]
    reply: str = ""


class StandaloneQuestionLLM(BaseModel):
    """P8: a follow-up ("explain it again", "and 3NF?") rewritten so it can be
    searched on its own."""

    question: str


class QuestionLLM(BaseModel):
    type: Literal["mcq", "short", "true_false", "multi"]
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question: str
    options: list[str] | None = None
    correct_index: int | None = None
    correct_indexes: list[int] | None = None  # multi only
    reference_answer: str
    key_points: list[str] = Field(default_factory=list)
    explanation: str = ""
    source: str  # label of the SOURCE block, e.g. "C2"


class QuestionBatchLLM(BaseModel):
    questions: list[QuestionLLM]


class GradeLLM(BaseModel):
    verdict: Literal["correct", "partially_correct", "wrong"]
    matched_key_points: list[str] = Field(default_factory=list)
    missing_key_points: list[str] = Field(default_factory=list)
    explanation: str
    score_hint: float | None = Field(default=None, ge=0, le=1)


class RoadmapTopicLLM(BaseModel):
    name: str
    summary: str = ""
    from_page: int
    to_page: int
    prerequisite_topic_indexes: list[int] = Field(default_factory=list)
    estimated_minutes: int = 0


class RoadmapLLM(BaseModel):
    """P4: one file's topics."""

    topics: list[RoadmapTopicLLM]


class FlashcardLLM(BaseModel):
    front: str
    back: str
    card_type: Literal["qa", "cloze"] = "qa"
    source: str


class FlashcardBatchLLM(BaseModel):
    """P9: cards from a few slides."""

    cards: list[FlashcardLLM]


class PlannerItemLLM(BaseModel):
    kind: Literal["task", "event"]
    title: str
    event_type: Literal["quiz", "project", "assignment", "deadline", "exam", "other"] | None = None
    date: str | None = None  # YYYY-MM-DD, the student's own calendar
    time: str | None = None  # HH:MM, 24-hour; none = all day
    remind: bool = False
    remind_before_minutes: int | None = None
    course: str | None = None


class PlannerIntentLLM(BaseModel):
    """P10: what a planner-looking chat message asks for."""

    intent: Literal["add", "list", "other"]
    items: list[PlannerItemLLM] = []


class SummaryDeadlineLLM(BaseModel):
    title: str
    type: Literal["quiz", "assignment", "project", "exam", "deadline", "other"] = "other"
    date: str | None = None  # YYYY-MM-DD
    time: str | None = None  # HH:MM, 24-hour
    confidence: Literal["high", "medium", "low"] = "medium"
    evidence: str = ""
    message_time: str | None = None
    course: str | None = None  # one of the student's course names


class SummaryActionLLM(BaseModel):
    text: str
    course: str | None = None
    assignee: str | None = None
    date: str | None = None
    time: str | None = None
    message_time: str | None = None


class SummaryAnnouncementLLM(BaseModel):
    text: str
    course: str | None = None
    author: str | None = None
    message_time: str | None = None


class ChatSummaryLLM(BaseModel):
    """P3: what a class group chat said that matters for studying."""

    short_summary: str
    deadlines: list[SummaryDeadlineLLM] = []
    action_items: list[SummaryActionLLM] = []
    announcements: list[SummaryAnnouncementLLM] = []


class PaperQuestionLLM(BaseModel):
    """P11: one choice question of an old exam paper, as printed."""

    number: str = ""
    type: Literal["mcq", "true_false", "multi"]
    question: str
    options: list[str] = []
    marks: float | None = None
    idea: str = ""  # the concept it tests, e.g. "worst case of quicksort"
    pattern: str = ""  # how it asks, e.g. "traces one pass on a small array"


class PastPaperLLM(BaseModel):
    """P11: what an old exam paper looks like, read from its pages."""

    title: str = ""
    duration_minutes: int | None = None
    total_marks: float | None = None
    style: list[str] = []
    other_questions: int = 0  # written questions (proofs, problems), left out
    questions: list[PaperQuestionLLM] = []


class StyledQuestionLLM(BaseModel):
    """P12: a new question written like one of the paper's (its slot)."""

    slot: str  # e.g. "S2"
    # Decided first: do the slot's slides cover its idea? Asked outright, the
    # AI declines more reliably than when only told to leave a slot out.
    covered: bool = True
    # The old question's answer as the AI solves it: a new question with the
    # same answer and nearly the same wording is the old one reworded.
    old_answers: list[str] = []
    type: Literal["mcq", "true_false", "multi"] = "mcq"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question: str = ""
    # Before the options: the AI solves its question first, then writes the
    # options around that answer (fewer wrong keys than the other way round).
    working: str = ""
    options: list[str] | None = None
    correct_index: int | None = None
    correct_indexes: list[int] | None = None  # multi only
    explanation: str = ""
    source: str = ""  # label of the SOURCE block, e.g. "C3"; none when not covered


class StyledQuestionBatchLLM(BaseModel):
    questions: list[StyledQuestionLLM] = []


class AnswerCheckLLM(BaseModel):
    """P13: a new question solved again, without its key."""

    id: str  # e.g. "Q2"
    working: str = ""
    answer_indexes: list[int] = []
    sound: bool = True
    # For a question written for an old exam's question: does it test the
    # same topic? (A writer short of slides on the idea drifts to another.)
    on_topic: bool = True


class AnswerCheckBatchLLM(BaseModel):
    checks: list[AnswerCheckLLM] = []
