from __future__ import annotations

import json
import os
from typing import Any

import httpx

from whatif_core.llm.base import ProviderError, ReasoningProvider


class OpenAIProvider(ReasoningProvider):
    name = "openai"
    privacy = "hosted"

    def __init__(self, model: str, timeout_seconds: float = 120.0, max_output_tokens: int = 6000) -> None:
        super().__init__(model, timeout_seconds, max_output_tokens)
        self.api_key = os.getenv("OPENAI_API_KEY", "")
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")

    def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        if not self.api_key:
            raise ProviderError("OPENAI_API_KEY is not set")
        if not self.model:
            raise ProviderError("An OpenAI model must be configured")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system + " Return valid JSON only."},
                {"role": "user", "content": user + "\n\nReturn the result as JSON matching this schema:\n" + json.dumps(schema)},
            ],
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
            return str(data["choices"][0]["message"]["content"])
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise ProviderError(f"OpenAI request failed: {exc}") from exc

    def doctor(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "OPENAI_API_KEY is not set"
        if not self.model:
            return False, "OpenAI model is empty"
        return True, "OpenAI credentials and model are configured"
