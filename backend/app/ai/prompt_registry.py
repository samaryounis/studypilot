"""Prompts live in versioned files (ai/prompts/*.md), never inside functions.

File format:
    ---
    name: p2_grounded_answer
    version: 1
    ---
    # SYSTEM
    ...text with {placeholders}...
    # USER
    ...
"""

import re
import string
from dataclasses import dataclass
from functools import cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent / "prompts"

_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
_SECTION = re.compile(r"^# (SYSTEM|USER)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    version: int
    system: str
    user: str

    @property
    def version_tag(self) -> str:
        return f"{self.name}@v{self.version}"


class PromptRegistry:
    def __init__(self, directory: Path = PROMPTS_DIR):
        self.directory = directory

    def get(self, name: str) -> PromptTemplate:
        return _load(self.directory / f"{name}.md")

    def render(self, name: str, **values: str) -> tuple[list[dict[str, str]], str]:
        """Fill the placeholders and return (chat messages, version tag).
        A missing or unexpected value raises instead of sending a broken prompt."""
        template = self.get(name)
        expected = _placeholders(template.system) | _placeholders(template.user)
        missing, extra = expected - values.keys(), values.keys() - expected
        if missing or extra:
            raise ValueError(
                f"Prompt {name}: missing {sorted(missing)}, unexpected {sorted(extra)}"
            )
        messages = [
            {"role": "system", "content": template.system.format_map(values)},
            {"role": "user", "content": template.user.format_map(values)},
        ]
        return messages, template.version_tag


@cache
def _load(path: Path) -> PromptTemplate:
    raw = path.read_text(encoding="utf-8")
    meta_match = _FRONT_MATTER.match(raw)
    if meta_match is None:
        raise ValueError(f"{path.name}: missing front matter")
    meta = dict(line.split(":", 1) for line in meta_match.group(1).splitlines() if ":" in line)
    body = raw[meta_match.end() :]
    parts = _SECTION.split(body)
    # parts = ["", "SYSTEM", system_text, "USER", user_text]
    sections = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    return PromptTemplate(
        name=meta["name"].strip(),
        version=int(meta["version"]),
        system=sections["SYSTEM"],
        user=sections["USER"],
    )


def _placeholders(text: str) -> set[str]:
    return {field for _, field, _, _ in string.Formatter().parse(text) if field}
