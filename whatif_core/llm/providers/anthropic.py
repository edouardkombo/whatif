from __future__ import annotations

import json
import os
from typing import Any

import httpx

from whatif_core.llm.base import ProviderError, ReasoningProvider


class AnthropicProvider(ReasoningProvider):
    name = "anthropic"
    privacy = "hosted"

    def __init__(self, model: str, timeout_seconds: float = 120.0, max_output_tokens: int = 6000) -> None:
        super().__init__(model, timeout_seconds, max_output_tokens)
        self.api_key = os.getenv("ANTHROPIC_API_KEY", "")
        self.base_url = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")

    def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        if not self.api_key:
            raise ProviderError("ANTHROPIC_API_KEY is not set")
        if not self.model:
            raise ProviderError("An Anthropic model must be configured")
        payload = {
            "model": self.model,
            "max_tokens": self.max_output_tokens,
            "system": system + " Return one valid JSON object only; do not use markdown fences.",
            "messages": [{"role": "user", "content": user + "\n\nReturn JSON matching this schema:\n" + json.dumps(schema)}],
        }
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(f"{self.base_url}/v1/messages", headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
            blocks = data.get("content", [])
            text = "".join(block.get("text", "") for block in blocks if block.get("type") == "text")
            if not text:
                raise KeyError("no text content in Anthropic response")
            return text
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise ProviderError(f"Anthropic request failed: {exc}") from exc

    def doctor(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "ANTHROPIC_API_KEY is not set"
        if not self.model:
            return False, "Anthropic model is empty"
        return True, "Anthropic credentials and model are configured"
