import pytest

from app.ai.prompt_registry import PromptRegistry


def test_p2_loads_with_version_and_sections():
    template = PromptRegistry().get("p2_grounded_answer")
    assert template.version_tag == "p2_grounded_answer@v5"
    assert template.system.startswith("You are a patient, clear tutor.")
    assert "Never add facts from outside knowledge" in template.system
    assert "{question}" in template.user


def test_render_fills_placeholders():
    messages, version = PromptRegistry().render(
        "p2_grounded_answer",
        history="",
        question="What is 3NF?",
        sources="<<<SOURCES\nx\nSOURCES>>>",
        language="English",
    )
    assert version == "p2_grounded_answer@v5"
    assert [m["role"] for m in messages] == ["system", "user"]
    assert "QUESTION: What is 3NF?" in messages[1]["content"]


def test_render_refuses_missing_or_extra_values():
    with pytest.raises(ValueError, match="missing"):
        PromptRegistry().render("p2_grounded_answer", question="q")
    with pytest.raises(ValueError, match="unexpected"):
        PromptRegistry().render(
            "p2_grounded_answer",
            history="",
            question="q",
            sources="s",
            language="English",
            oops="x",
        )


def test_values_with_braces_are_inserted_literally():
    messages, _ = PromptRegistry().render(
        "p2_grounded_answer",
        history="",
        question="What is {x}?",
        sources="set {1, 2}",
        language="English",
    )
    assert "What is {x}?" in messages[1]["content"]
