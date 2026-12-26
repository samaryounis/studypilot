"""ExtractiveFakeLLM: an offline stand-in for development. No key, no cost,
no intelligence: it copies sentences from the sources it is given, so every
pipeline (ask, quiz generation, grading) can be tried end to end. Real
quality needs a real model.
"""

import itertools
import json
import re
from collections.abc import AsyncIterator
from datetime import date, timedelta

from pydantic import BaseModel

from app.ai.llm import LLMClient, Messages, Reply, Role
from app.ai.schemas import (
    AnswerCheckBatchLLM,
    ChatSummaryLLM,
    ConversationLLM,
    FlashcardBatchLLM,
    GradeLLM,
    GroundedAnswerLLM,
    PastPaperLLM,
    PlannerIntentLLM,
    QuestionBatchLLM,
    RoadmapLLM,
    StandaloneQuestionLLM,
    StyledQuestionBatchLLM,
)
from app.ai.usage import CallUsage

_BLOCK = re.compile(r"^\[([SC]\d+)\] .*?title: (.*)$", re.MULTILINE)
_SENTENCE_END = re.compile(r"(?<=[.!?؟])\s")
_REQUEST = re.compile(r"Create exactly these questions: ([0-9a-z_, ]+) \(")
_COUNT = re.compile(r"(\d+) (mcq|short|true_false|multi)")
_OUTLINE_LINE = re.compile(r"^p\.(\d+)(?:-\d+)? \| (.*?) \| ", re.MULTILINE)
_WORD = re.compile(r"\w{3,}", re.UNICODE)
_PAPER_QUESTION = re.compile(r"^(\d+)[.)]\s+(.+)$")
_OPTION_LINE = re.compile(r"^\(?[a-fA-F][.)]\s")
_OPTION = re.compile(r"\(?([a-fA-F])[.)]\s+(.+?)(?=\s+\(?[a-fA-F][.)]\s|$)")
_TRUE_FALSE = re.compile(r"\(\s*T\s*/\s*F\s*\)|true or false", re.IGNORECASE)
_TIME = re.compile(r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?)\b", re.IGNORECASE)
_SLOT = re.compile(r"^\[(S\d+)\] type: (\w+), options: (\d+), sources: (.*)$", re.MULTILINE)
# A question to check (P13): its label and its numbered options.
_CHECKED = re.compile(
    r"^\[(Q\d+)\] [^\n]*\n(?:topic: [^\n]*\n)?question: [^\n]*\noptions:\n((?:\d+\. [^\n]*\n?)+)",
    re.MULTILINE,
)


# Numbers generated questions so batches never repeat each other's text.
_SERIAL = itertools.count(1)


def _blocks(text: str) -> list[tuple[str, str, str]]:
    """(label, title, body) for each numbered source block."""
    headers = list(_BLOCK.finditer(text))
    out = []
    for i, h in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else text.rfind(">>>")
        out.append((h.group(1), h.group(2).strip(), " ".join(text[h.end() : end].split())))
    return out


def _first_sentence(text: str) -> str:
    """First real sentence: skips fragments like "7." from numbered lists."""
    sentences = _SENTENCE_END.split(text)
    return next((s for s in sentences if len(s.split()) >= 4), text)[:300]


def _text(content) -> str:
    """A message's text: its text parts when it also carries files."""
    if isinstance(content, str):
        return content
    return "\n".join(p.get("text", "") for p in content if p.get("type") == "text")


def _between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    j = text.find(end, i + len(start))
    return text[i + len(start) : j].strip() if i >= 0 and j >= 0 else ""


_SMALL_TALK = re.compile(
    r"^\W*(hi|hello|hey|thanks|thank you|ok|bye|اهلا|أهلا|هاي|السلام عليكم|شكرا|ازيك)\W*$"
)


class ExtractiveFakeLLM(LLMClient):
    model_name = "fake-extractive-v1"

    async def _complete_json(self, role: Role, schema: type[BaseModel], messages: Messages) -> dict:
        """The reply, with tokens counted the rough way (4 characters each), so
        the usage page has numbers offline too."""
        reply = self._reply(schema, messages)
        read = sum(len(_text(m["content"])) for m in messages)
        usage = CallUsage(self.model_name, read // 4, len(json.dumps(reply)) // 4)
        return Reply(reply, usage)

    def _reply(self, schema: type[BaseModel], messages: Messages) -> dict:
        system, user = messages[0]["content"], _text(messages[-1]["content"])
        if schema is PastPaperLLM:
            return self._past_paper(user)
        if schema is StyledQuestionBatchLLM:
            return self._styled_questions(user)
        if schema is AnswerCheckBatchLLM:
            return self._check_answers(user)
        if schema is GroundedAnswerLLM:
            return self._grounded_answer(user)
        if schema is ConversationLLM:
            return self._conversation(user)
        if schema is StandaloneQuestionLLM:  # no rewriting offline: search the message
            return {"question": _between(user, "<<<MESSAGE", "MESSAGE>>>").strip()}
        if schema is QuestionBatchLLM:
            return self._questions(system, user)
        if schema is GradeLLM:
            return self._grade(user)
        if schema is RoadmapLLM:
            return self._roadmap(user)
        if schema is FlashcardBatchLLM:
            return self._flashcards(system, user)
        if schema is PlannerIntentLLM:
            return self._planner(system, user)
        if schema is ChatSummaryLLM:
            return self._chat_summary(system, user)
        raise NotImplementedError(f"The fake LLM cannot produce {schema.__name__}")

    async def _stream_json(
        self, role: Role, schema: type[BaseModel], messages: Messages
    ) -> AsyncIterator[dict]:
        """Answers arrive a few words at a time, like a real model's stream."""
        full = await self._complete_json(role, schema, messages)
        answer = full.get("answer")
        if schema is not GroundedAnswerLLM or not answer:
            yield full
            return
        words = answer.split(" ")
        for end in range(3, len(words), 3):
            yield {"status": full["status"], "answer": " ".join(words[:end])}
        yield full

    @staticmethod
    def _chat_summary(system: str, user: str) -> dict:
        """Offline stand-in for P3: a message with "quiz" is a quiz a week
        after it (low confidence: the fake cannot read dates); one with
        "bring" or "please" is an action item; anything a "Dr." wrote is an
        announcement. A message naming one of the student's courses is
        about that course."""
        listed = re.search(r"The student's courses: (.*)", system)
        courses = [c.strip() for c in listed.group(1).split(";")] if listed else []

        def course_of(text: str) -> str | None:
            return next((c for c in courses if c and c.lower() in text.lower()), None)

        line = re.compile(r"^\[(\d{4}-\d{2}-\d{2}) \w+ (\d{2}:\d{2})\] ([^:]+): (.*)$")
        rows = [m.groups() for m in map(line.match, user.splitlines()) if m]
        deadlines, actions, news = [], [], []
        for day, hhmm, author, text in rows:
            when = f"{day} {hhmm}"
            low = text.lower()
            if "quiz" in low:
                due = (date.fromisoformat(day) + timedelta(days=7)).isoformat()
                deadlines.append(
                    {
                        "title": text[:60],
                        "type": "quiz",
                        "date": due,
                        "confidence": "low",
                        "evidence": text[:120],
                        "message_time": when,
                        "course": course_of(text),
                    }
                )
            elif "bring" in low or "please" in low:
                actions.append({"text": text, "assignee": "everyone", "message_time": when})
            elif author.startswith("Dr."):
                news.append({"text": text, "author": author, "message_time": when})
        summary = (
            f"The group sent {len(rows)} messages about the course."
            if rows
            else ("Nothing in these messages matters for studying.")
        )
        return {
            "short_summary": summary,
            "deadlines": deadlines,
            "action_items": actions,
            "announcements": news,
        }

    @staticmethod
    def _planner(system: str, user: str) -> dict:
        """Just enough to try the planner chat offline: "what ... due/have"
        lists; "quiz" adds a quiz in two days; "remind me to X" adds task X
        for tomorrow at 20:00 with a reminder. Anything else is "other"."""
        message = _between(user, "<<<MESSAGE", "MESSAGE>>>").strip()
        low = message.lower()
        today = date.fromisoformat(re.search(r"\d{4}-\d{2}-\d{2}", system).group())
        if "what" in low and ("due" in low or "have" in low):
            return {"intent": "list", "items": []}
        if "quiz" in low:
            day = (today + timedelta(days=2)).isoformat()
            item = {"kind": "event", "title": "Quiz", "event_type": "quiz", "date": day}
            return {"intent": "add", "items": [item]}
        if "remind me to " in low:
            title = re.split(r" tomorrow| at ", message[low.index("remind me to ") + 13 :])[0]
            item = {
                "kind": "task",
                "title": title.strip().capitalize(),
                "date": (today + timedelta(days=1)).isoformat(),
                "time": "20:00",
                "remind": True,
            }
            return {"intent": "add", "items": [item]}
        return {"intent": "other", "items": []}

    @staticmethod
    def _flashcards(system: str, user: str) -> dict:
        """One card per source block: its title as the question, its first
        sentence (25 words at most) as the answer."""
        wanted = re.search(r"Create up to (\d+) flashcards", system)
        n = int(wanted.group(1)) if wanted else 5
        cards = []
        for label, title, body in _blocks(user)[:n]:
            if len(body.split()) < 4:
                continue
            serial = next(_SERIAL)
            cards.append(
                {
                    "front": f"What is said about {title}? (#{serial})",
                    "back": " ".join(_first_sentence(body).split()[:25]),
                    "card_type": "qa",
                    "source": label,
                }
            )
        return {"cards": cards}

    @staticmethod
    def _roadmap(user: str) -> dict:
        """A topic every 5 outline lines, named after the first slide title."""
        lines = [m.groups() for m in _OUTLINE_LINE.finditer(user)]
        topics = []
        for start in range(0, len(lines), 5):
            group = lines[start : start + 5]
            topics.append(
                {
                    "name": group[0][1].strip(),
                    "summary": f"Slides about {group[0][1].strip()}.",
                    "from_page": int(group[0][0]),
                    "to_page": int(group[-1][0]),
                    "prerequisite_topic_indexes": [len(topics) - 1] if topics else [],
                    "estimated_minutes": 2 * len(group),
                }
            )
        return {"topics": topics}

    @staticmethod
    def _conversation(user: str) -> dict:
        """Greetings and thanks are small talk; everything else is a question."""
        message = _between(user, "<<<MESSAGE", "MESSAGE>>>").lower()
        if _SMALL_TALK.search(message):
            return {"kind": "small_talk", "reply": "Hi! Ask me anything about your slides."}
        return {"kind": "course_question", "reply": ""}

    @staticmethod
    def _grounded_answer(user: str) -> dict:
        blocks = _blocks(user)
        if not blocks:
            return {"status": "not_found", "answer": "", "used_sources": []}
        label, _, body = blocks[0]
        return {
            "status": "answered",
            "answer": f"{_first_sentence(body)} [{label}]",
            "used_sources": [label],
        }

    @staticmethod
    def _questions(system: str, user: str) -> dict:
        match = _REQUEST.search(system)
        wanted = [(t, int(k)) for k, t in _COUNT.findall(match.group(1))] if match else []
        plan = [t for t, k in wanted for _ in range(k)] or ["short"] * 3
        blocks = [(lbl, title, _first_sentence(body)) for lbl, title, body in _blocks(user)]
        statements = [s for _, _, s in blocks]
        questions = []
        for i, kind in enumerate(plan):
            label, title, sentence = blocks[i % len(blocks)]
            topic = title if title and title != "-" else "this part of the slides"
            serial = next(_SERIAL)
            if kind == "mcq":
                # Wrong options: other slides' statements, padded with filler
                # when the sources have fewer than four.
                others = [s for s in dict.fromkeys(statements) if s != sentence][:3]
                others += [f"Not in these slides ({k})" for k in range(1, 3 - len(others) + 1)]
                correct = i % 4
                options = others[:correct] + [sentence] + others[correct:]
                questions.append({
                    "type": "mcq", "source": label, "correct_index": correct,
                    "question": f'Which statement is from the slides about "{topic}"? (#{serial})',
                    "options": options, "reference_answer": sentence,
                    "explanation": f'The slides about "{topic}" say: {sentence}',
                })  # fmt: skip
            elif kind == "multi":
                # Right options: this slide's statement and its title; wrong
                # ones: filler that is in no slide.
                options = [
                    sentence,
                    f'A point about "{topic}"',
                    "Not in these slides (1)",
                    "Not in these slides (2)",
                ]
                questions.append({
                    "type": "multi", "source": label, "correct_indexes": [0, 1],
                    "question": f'Which are about "{topic}"? Pick all that apply. (#{serial})',
                    "options": options, "reference_answer": sentence,
                    "explanation": f'The slides about "{topic}" say: {sentence}',
                })  # fmt: skip
            elif kind == "true_false":
                questions.append({
                    "type": "true_false", "source": label, "correct_index": 0,
                    "question": f"True or false (#{serial}): {sentence}",
                    "options": ["True", "False"],
                    "reference_answer": "True",
                    "explanation": f"True. The slides state: {sentence}",
                })  # fmt: skip
            else:
                words = sentence.split()
                half = max(1, len(words) // 2)
                questions.append({
                    "type": "short", "source": label,
                    "question": f'What do the slides say about "{topic}"? (#{serial})',
                    "reference_answer": sentence,
                    "key_points": [" ".join(words[:half]), " ".join(words[half:])],
                    "explanation": f"The slides state: {sentence}",
                })  # fmt: skip
        return {"questions": questions}

    @staticmethod
    def _past_paper(user: str) -> dict:
        """Offline stand-in for P11. It can't see pages, so it reads the PDF's
        text (a photo has none: it finds nothing). A numbered line is a
        question, lines starting "a)" its options; "(T/F)" makes it true or
        false, "all that apply" choose-all, and one without options is a
        written question. The time comes from "2 hours" near the top."""
        text = _between(user, "<<<PAPER_TEXT", "PAPER_TEXT>>>")
        lines = [ln.strip() for ln in text.splitlines()]
        lines = [ln for ln in lines if ln and not ln.startswith("--- page")]
        minutes = None
        for line in lines[:5]:
            if match := _TIME.search(line):
                unit = 60 if match.group(2).lower().startswith("h") else 1
                minutes = round(float(match.group(1)) * unit)
                break
        # A question or its options can wrap onto more lines; a "Part II"
        # heading ends the question before it.
        found: list[dict] = []
        for line in lines:
            if match := _PAPER_QUESTION.match(line):
                found.append({"number": match.group(1), "stem": match.group(2), "options": ""})
            elif re.match(r"(part|section)\b", line, re.IGNORECASE):
                found.append({"number": "", "stem": "", "options": ""})  # a break, dropped below
            elif found and (found[-1]["options"] or _OPTION_LINE.match(line)):
                found[-1]["options"] += " " + line
            elif found:
                found[-1]["stem"] += " " + line
        questions, written = [], 0
        for q in found:
            stem = " ".join(q["stem"].split())
            if not stem:
                continue
            options = [o.strip() for _, o in _OPTION.findall(q["options"].strip())]
            if _TRUE_FALSE.search(stem):
                kind, options = "true_false", []
                stem = _TRUE_FALSE.sub("", stem).strip()
            elif options:
                kind = "multi" if "all that apply" in stem.lower() else "mcq"
            else:
                written += 1
                continue
            questions.append({
                "number": q["number"], "type": kind, "question": stem, "options": options,
                "idea": " ".join(stem.split()[:6]), "pattern": "asks about it directly",
            })  # fmt: skip
        return {
            "title": lines[0] if lines else "",
            "duration_minutes": minutes,
            "style": ["Short, direct questions"] if questions else [],
            "other_questions": written,
            "questions": questions,
        }

    @staticmethod
    def _styled_questions(user: str) -> dict:
        """Offline stand-in for P12: per slot, a question of the slot's type
        and number of options, made from its first source's first sentence."""
        blocks = {label: (title, _first_sentence(body)) for label, title, body in _blocks(user)}
        questions = []
        for slot, kind, n, sources in _SLOT.findall(user):
            labels = [lb.strip() for lb in sources.split(",") if lb.strip() in blocks]
            if not labels:
                continue  # nothing found for this idea: no question, as the prompt asks
            label = labels[0]
            title, sentence = blocks[label]
            topic = title if title and title != "-" else "this part of the slides"
            serial = next(_SERIAL)
            fillers = [f"Not in these slides ({k})" for k in range(1, int(n))]
            if kind == "true_false":
                questions.append({
                    "slot": slot, "type": kind, "source": label, "correct_index": 0,
                    "question": f"True or false (#{serial}): {sentence}",
                    "options": ["True", "False"],
                    "explanation": f"True. The slides state: {sentence}",
                })  # fmt: skip
            elif kind == "multi":
                questions.append({
                    "slot": slot, "type": kind, "source": label, "correct_indexes": [0, 1],
                    "question": f'Which are about "{topic}"? Choose all that apply. (#{serial})',
                    "options": [sentence, f'A point about "{topic}"', *fillers[: int(n) - 2]],
                    "explanation": f'The slides about "{topic}" say: {sentence}',
                })  # fmt: skip
            else:
                questions.append({
                    "slot": slot, "type": "mcq", "source": label, "correct_index": 0,
                    "question": f'Which of these is true of "{topic}"? (#{serial})',
                    "options": [sentence, *fillers],
                    "explanation": f'The slides about "{topic}" say: {sentence}',
                })  # fmt: skip
        return {"questions": questions}

    @staticmethod
    def _check_answers(user: str) -> dict:
        """Offline stand-in for P13: true, or the options that aren't the
        offline writer's fillers; what it wrote, so its questions pass."""
        checks = []
        for label, options in _CHECKED.findall(user):
            texts = [line.split(". ", 1)[1] for line in options.strip().splitlines()]
            right = [i for i, t in enumerate(texts) if not t.startswith("Not in these slides")]
            if texts == ["True", "False"]:
                right = [0]
            checks.append({"id": label, "working": "offline", "answer_indexes": right})
        return {"checks": checks}

    @staticmethod
    def _grade(user: str) -> dict:
        """Word overlap with the reference answer: a crude stand-in for meaning."""
        reference = _between(user, "REFERENCE ANSWER:", "\nKEY POINTS:")
        answer = _between(user, "<<<STUDENT_ANSWER", "STUDENT_ANSWER>>>")
        ref_words = {w.lower() for w in _WORD.findall(reference)}
        found = {w.lower() for w in _WORD.findall(answer)} & ref_words
        ratio = len(found) / len(ref_words) if ref_words else 0.0
        if ratio >= 0.6:
            verdict = "correct"
        elif ratio >= 0.25:
            verdict = "partially_correct"
        else:
            verdict = "wrong"
        return {
            "verdict": verdict,
            "score_hint": round(ratio, 2),
            "explanation": (
                f"Your answer covers {len(found)} of {len(ref_words)} key words. "
                f"The expected idea: {reference}"
            ),
        }
