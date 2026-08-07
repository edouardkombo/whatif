from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import httpx

from whatif_core.llm.base import ProviderError, ReasoningProvider


class OllamaProvider(ReasoningProvider):
    name = "ollama"
    privacy = "local"

    def __init__(
        self,
        model: str,
        base_url: str = "http://localhost:11434",
        timeout_seconds: float = 120.0,
        max_output_tokens: int = 6000,
    ) -> None:
        super().__init__(model, timeout_seconds, max_output_tokens)
        self.base_url = base_url.rstrip("/")
        parsed = urlparse(self.base_url)
        hostname = (parsed.hostname or "").lower()
        self.privacy = "local" if hostname in {"localhost", "127.0.0.1", "::1"} else "hosted"

    def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": schema,
            "stream": False,
            "options": {"temperature": 0},
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
            return str(data["message"]["content"])
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise ProviderError(f"Ollama request failed: {exc}") from exc

    def doctor(self) -> tuple[bool, str]:
        try:
            with httpx.Client(timeout=min(self.timeout_seconds, 5.0)) as client:
                response = client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                models = [item.get("name", "") for item in response.json().get("models", [])]
            if self.model and self.model not in models:
                return False, f"Ollama reachable, but model '{self.model}' is not installed"
            return True, f"Ollama reachable; {len(models)} model(s) available"
        except Exception as exc:  # doctor must never crash the CLI
            return False, f"Ollama unreachable at {self.base_url}: {exc}"
