from __future__ import annotations

from typing import Any

from whatif_core.llm.base import ReasoningProvider


class DisabledProvider(ReasoningProvider):
    name = "none"
    privacy = "local"

    def __init__(self) -> None:
        super().__init__(model="")

    def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        return '{"scenarios": []}'

    def doctor(self) -> tuple[bool, str]:
        return True, "AI disabled; deterministic analysis remains available"
