from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ProviderError(RuntimeError):
    pass


class ReasoningProvider(ABC):
    name: str = "base"
    privacy: str = "hosted"

    def __init__(self, model: str, timeout_seconds: float = 120.0, max_output_tokens: int = 6000):
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.max_output_tokens = max_output_tokens

    @abstractmethod
    def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        raise NotImplementedError

    def doctor(self) -> tuple[bool, str]:
        return True, "provider configured"
