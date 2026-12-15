from pydantic import BaseModel

from app.ai.llm import LLMClient, Messages, Role


class ScriptedLLM(LLMClient):
    """Returns pre-written outputs in order and records every prompt it got."""

    def __init__(self, *outputs: dict):
        self.outputs = list(outputs)
        self.calls: list[Messages] = []

    async def _complete_json(self, role: Role, schema: type[BaseModel], messages: Messages) -> dict:
        self.calls.append(messages)
        if not self.outputs:
            raise AssertionError("ScriptedLLM ran out of outputs")
        return self.outputs.pop(0)
