"""GeminiLLM's own logic, with the network call replaced: which model each
role uses, and how provider failures become errors the student understands."""

import pytest
from langchain_core.exceptions import OutputParserException
from pydantic import BaseModel

from app.ai.gemini import GeminiEmbedder, GeminiLLM
from app.core.config import Settings
from app.core.errors import AIUnavailable


class Answer(BaseModel):
    text: str


class FakeRunnable:
    def __init__(self, outcome, model, calls):
        self.outcome, self.model, self.calls = outcome, model, calls

    async def ainvoke(self, messages):
        self.calls.append(self.model)
        outcome = self.outcome(self.model) if callable(self.outcome) else self.outcome
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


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
    result = await llm.generate_structured("chat", Answer, MESSAGES, prompt_version="t@v1")
    assert result == Answer(text="ok")


async def test_unparseable_output_is_retried_then_reported(monkeypatch):
    llm = make_llm(monkeypatch, OutputParserException("bad json"))
    with pytest.raises(AIUnavailable, match="invalid answer"):
        await llm.generate_structured("bulk", Answer, MESSAGES, prompt_version="t@v1")


async def test_overloaded_model_falls_back_to_the_other_one(monkeypatch):
    calls = []
    llm = make_llm(
        monkeypatch,
        lambda model: RuntimeError("503 high demand") if model == "chat-model" else {"text": "ok"},
        calls,
    )
    result = await llm.generate_structured("chat", Answer, MESSAGES, prompt_version="t@v1")
    assert result == Answer(text="ok")
    assert calls == ["chat-model", "fallback-model"]


async def test_both_models_failing_becomes_ai_unavailable(monkeypatch):
    calls = []
    llm = make_llm(monkeypatch, RuntimeError("429 Resource exhausted"), calls)
    with pytest.raises(AIUnavailable, match="busy"):
        await llm.generate_structured("bulk", Answer, MESSAGES, prompt_version="t@v1")
    assert calls == ["bulk-model", "fallback-model"]  # each tried once, then a clear error


def test_embedder_name_includes_dimension():
    embedder = GeminiEmbedder(
        Settings(_env_file=None, database_url="x", google_api_key="k", embedding_model="emb-1")
    )
    assert embedder.model_name == "emb-1-768"
