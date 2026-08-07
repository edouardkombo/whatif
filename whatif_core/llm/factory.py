from __future__ import annotations

from whatif_core.config import AIConfig
from whatif_core.llm.base import ReasoningProvider
from whatif_core.llm.providers.anthropic import AnthropicProvider
from whatif_core.llm.providers.disabled import DisabledProvider
from whatif_core.llm.providers.ollama import OllamaProvider
from whatif_core.llm.providers.openai import OpenAIProvider


def create_provider(config: AIConfig) -> ReasoningProvider:
    provider = config.provider.lower().strip()
    if provider in {"", "none", "off", "disabled"}:
        return DisabledProvider()
    if provider == "ollama":
        return OllamaProvider(
            model=config.model,
            base_url=config.base_url,
            timeout_seconds=config.timeout_seconds,
            max_output_tokens=config.max_output_tokens,
        )
    if provider == "openai":
        return OpenAIProvider(config.model, config.timeout_seconds, config.max_output_tokens)
    if provider in {"anthropic", "claude"}:
        return AnthropicProvider(config.model, config.timeout_seconds, config.max_output_tokens)
    raise ValueError(f"Unsupported AI provider: {config.provider}")
