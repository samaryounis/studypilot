"""GeminiLLM's own logic, with the network call replaced: which model each
role uses, how provider failures become errors the student understands, and
the tokens each call is logged with."""

import pytest
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from pydantic import BaseModel

from app.ai.gemini import GeminiEmbedder, GeminiLLM
from app.core.config import Settings
from app.core.errors import AIUnavailable


class Answer(BaseModel):
    text: str


class FakeRunnable:
    def __init__(self, outcome, model, calls):
        self.outcome, self.model, self.calls = outcome, model, calls

    async def ainvoke(self, messages, config=None):
        self.calls.append(self.model)
        outcome = self.outcome(self.model) if callable(self.outcome) else self.outcome
        if isinstance(outcome, Exception):
            raise outcome
        _report_tokens(config, self.model)
        return outcome

    async def astream(self, messages, config=None):
        self.calls.append(self.model)
        outcome = self.outcome(self.model) if callable(self.outcome) else self.outcome
        if isinstance(outcome, Exception):
            raise outcome
        for end in range(1, len(outcome["text"]) + 1):  # the reply so far, like Gemini's
            yield {"text": outcome["text"][:end]}
        _report_tokens(config, self.model)


def _report_tokens(config, model):
    """What LangChain's Gemini model does at the end of a call."""
    message = AIMessage(
        content="",
        usage_metadata={"input_tokens": 12, "output_tokens": 5, "total_tokens": 17},
        response_metadata={"model_name": model},
    )
    for callback in (config or {}).get("callbacks", []):
        callback.on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]))


class Collect:
    """A usage log that keeps the calls in a list."""

    def __init__(self):
        self.events = []

    async def record(self, event):
        self.events.append(event)


def make_llm(monkeypatch, outcome, calls=None) -> GeminiLLM:
    calls = [] if calls is None else calls
    llm = GeminiLLM(
        Settings(
            _env_file=None,
            database_url="x",
            llm_provider="gemini",
            google_api_key="test-key",
            llm_chat_model="chat-model",
            llm_bulk_model="bulk-model",
            llm_fallback_model="fallback-model",
        )
    )
    monkeypatch.setattr(
        type(next(iter(llm._clients.values()))),
        "with_structured_output",
        lambda self, *a, **k: FakeRunnable(outcome, self.model, calls),
    )
    return llm


MESSAGES = [{"role": "user", "content": "hi"}]


def test_each_role_has_its_own_model(monkeypatch):
    llm = make_llm(monkeypatch, {"text": "ok"})
    assert llm.model_for("chat") == "chat-model"
    assert llm.model_for("bulk") == "bulk-model"


async def test_valid_output_is_returned(monkeypatch):
    llm = make_llm(monkeypatch, {"text": "ok"})
    result = await llm.generate_structured(
        "chat", Answer, MESSAGES, prompt_version="t@v1", feature="chat"
    )
    assert result == Answer(text="ok")


async def test_unparseable_output_is_retried_then_reported(monkeypatch):
    llm = make_llm(monkeypatch, OutputParserException("bad json"))
    with pytest.raises(AIUnavailable, match="invalid answer"):
        await llm.generate_structured(
            "bulk", Answer, MESSAGES, prompt_version="t@v1", feature="chat"
        )


async def test_overloaded_model_falls_back_to_the_other_one(monkeypatch):
    calls = []
    llm = make_llm(
        monkeypatch,
        lambda model: RuntimeError("503 high demand") if model == "chat-model" else {"text": "ok"},
        calls,
    )
    result = await llm.generate_structured(
        "chat", Answer, MESSAGES, prompt_version="t@v1", feature="chat"
    )
    assert result == Answer(text="ok")
    assert calls == ["chat-model", "fallback-model"]


async def test_both_models_failing_becomes_ai_unavailable(monkeypatch):
    calls = []
    llm = make_llm(monkeypatch, RuntimeError("429 Resource exhausted"), calls)
    with pytest.raises(AIUnavailable, match="busy"):
        await llm.generate_structured(
            "bulk", Answer, MESSAGES, prompt_version="t@v1", feature="chat"
        )
    assert calls == ["bulk-model", "fallback-model"]  # each tried once, then a clear error


async def test_each_call_is_logged_with_the_tokens_gemini_reports(monkeypatch):
    llm = make_llm(
        monkeypatch,
        lambda model: RuntimeError("503 high demand") if model == "chat-model" else {"text": "ok"},
    )
    llm.usage_sink = Collect()
    await llm.generate_structured("chat", Answer, MESSAGES, prompt_version="t@v1", feature="chat")
    [call] = llm.usage_sink.events  # the busy model answered nothing: no tokens, no row
    assert (call.feature, call.model, call.prompt_version) == ("chat", "fallback-model", "t@v1")
    assert (call.input_tokens, call.output_tokens) == (12, 5)
    assert call.latency_ms >= 0


async def test_a_retry_is_logged_as_a_second_call(monkeypatch):
    llm = make_llm(monkeypatch, OutputParserException("bad json"))
    llm.usage_sink = Collect()
    with pytest.raises(AIUnavailable):
        await llm.generate_structured(
            "bulk", Answer, MESSAGES, prompt_version="t@v1", feature="quiz_gen"
        )
    assert [(c.feature, c.model) for c in llm.usage_sink.events] == [("quiz_gen", "bulk-model")] * 2


async def test_a_streamed_reply_is_shown_once_and_logged_with_its_tokens(monkeypatch):
    llm = make_llm(monkeypatch, {"text": "hello"})
    llm.usage_sink = Collect()
    items = [
        i
        async for i in llm.stream_structured(
            "chat", Answer, MESSAGES, prompt_version="t@v1", feature="chat"
        )
    ]
    # The reply again at the end (sent with its token count) isn't shown twice.
    assert [i["text"] for i in items[:-1]] == ["h", "he", "hel", "hell", "hello"]
    assert items[-1] == Answer(text="hello")
    [call] = llm.usage_sink.events
    assert (call.model, call.input_tokens, call.output_tokens) == ("chat-model", 12, 5)


def test_embedder_name_includes_dimension():
    embedder = GeminiEmbedder(
        Settings(_env_file=None, database_url="x", google_api_key="k", embedding_model="emb-1")
    )
    assert embedder.model_name == "emb-1-768"
