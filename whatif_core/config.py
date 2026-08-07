from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_INCLUDE = [
    "**/*.py", "**/*.js", "**/*.jsx", "**/*.ts", "**/*.tsx", "**/*.go",
    "**/*.java", "**/*.kt", "**/*.php", "**/*.rb", "**/*.cs", "**/*.rs",
    "**/*.sql", "**/*.graphql", "**/*.gql", "**/*.md", "**/*.rst", "**/*.txt",
    "**/*.json", "**/*.yaml", "**/*.yml", "**/*.toml", "**/*.qscript",
]
DEFAULT_EXCLUDE = [
    "**/.git/**", "**/.whatif/**", "**/.venv/**", "**/venv/**",
    "**/node_modules/**", "**/dist/**", "**/build/**", "**/coverage/**",
    "**/__pycache__/**", "**/*.min.js", "**/*.map", "**/.env", "**/.env.*",
    "**/*secret*", "**/*credential*", "**/*.pem", "**/*.key", "**/whatif.toml",
]


@dataclass(slots=True)
class AnalysisConfig:
    base_ref: str = ""
    head_ref: str = "HEAD"
    blast_radius_depth: int = 2
    max_file_bytes: int = 250_000
    max_context_chars: int = 180_000
    max_findings: int = 30


@dataclass(slots=True)
class IngestConfig:
    include: list[str] = field(default_factory=lambda: list(DEFAULT_INCLUDE))
    exclude: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDE))


@dataclass(slots=True)
class AIConfig:
    provider: str = "ollama"
    model: str = "qwen3"
    base_url: str = "http://localhost:11434"
    timeout_seconds: float = 120.0
    retries: int = 2
    max_output_tokens: int = 6000
    require_ai: bool = False


@dataclass(slots=True)
class TestsConfig:
    generate: bool = True
    output_dir: str = ".whatif/tests"
    allow_browser: bool = True


@dataclass(slots=True)
class WhatIfConfig:
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    ingest: IngestConfig = field(default_factory=IngestConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    tests: TestsConfig = field(default_factory=TestsConfig)


def _merge_dataclass(instance: Any, values: dict[str, Any]) -> None:
    for key, value in values.items():
        if hasattr(instance, key):
            setattr(instance, key, value)


def load_config(root: Path, explicit: Path | None = None) -> WhatIfConfig:
    cfg = WhatIfConfig()
    path = explicit or (root / "whatif.toml")
    if path.exists():
        with path.open("rb") as handle:
            data = tomllib.load(handle)
        _merge_dataclass(cfg.analysis, data.get("analysis", {}))
        _merge_dataclass(cfg.ingest, data.get("ingest", {}))
        _merge_dataclass(cfg.ai, data.get("ai", {}))
        _merge_dataclass(cfg.tests, data.get("tests", {}))

    cfg.ai.provider = os.getenv("WHATIF_PROVIDER", cfg.ai.provider)
    cfg.ai.model = os.getenv("WHATIF_MODEL", cfg.ai.model)
    cfg.ai.base_url = os.getenv("WHATIF_AI_BASE_URL", cfg.ai.base_url)
    if os.getenv("WHATIF_TIMEOUT"):
        cfg.ai.timeout_seconds = float(os.environ["WHATIF_TIMEOUT"])
    if os.getenv("WHATIF_MAX_FINDINGS"):
        cfg.analysis.max_findings = int(os.environ["WHATIF_MAX_FINDINGS"])
    validate_config(cfg)
    return cfg


def validate_config(config: WhatIfConfig) -> None:
    def require_int(name: str, value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer")
        return value

    def require_number(name: str, value: object) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a number")
        return float(value)

    if not isinstance(config.analysis.base_ref, str) or not isinstance(config.analysis.head_ref, str):
        raise ValueError("analysis.base_ref and analysis.head_ref must be strings")
    depth = require_int("analysis.blast_radius_depth", config.analysis.blast_radius_depth)
    max_file_bytes = require_int("analysis.max_file_bytes", config.analysis.max_file_bytes)
    max_context_chars = require_int("analysis.max_context_chars", config.analysis.max_context_chars)
    max_findings = require_int("analysis.max_findings", config.analysis.max_findings)
    if depth < 0 or depth > 8:
        raise ValueError("analysis.blast_radius_depth must be between 0 and 8")
    if max_file_bytes < 1_024:
        raise ValueError("analysis.max_file_bytes must be at least 1024")
    if max_context_chars < 1_000:
        raise ValueError("analysis.max_context_chars must be at least 1000")
    if max_findings < 1 or max_findings > 200:
        raise ValueError("analysis.max_findings must be between 1 and 200")

    for name, patterns in (("ingest.include", config.ingest.include), ("ingest.exclude", config.ingest.exclude)):
        if not isinstance(patterns, list) or not all(isinstance(item, str) for item in patterns):
            raise ValueError(f"{name} must be a list of strings")

    if not isinstance(config.ai.provider, str):
        raise ValueError("ai.provider must be a string")
    if config.ai.provider.lower().strip() not in {"", "none", "off", "disabled", "ollama", "openai", "anthropic", "claude"}:
        raise ValueError(f"Unsupported AI provider: {config.ai.provider}")
    if not isinstance(config.ai.model, str):
        raise ValueError("ai.model must be a string")
    if not isinstance(config.ai.base_url, str):
        raise ValueError("ai.base_url must be a string")
    timeout = require_number("ai.timeout_seconds", config.ai.timeout_seconds)
    retries = require_int("ai.retries", config.ai.retries)
    max_output_tokens = require_int("ai.max_output_tokens", config.ai.max_output_tokens)
    if timeout <= 0:
        raise ValueError("ai.timeout_seconds must be greater than zero")
    if retries < 0 or retries > 10:
        raise ValueError("ai.retries must be between 0 and 10")
    if max_output_tokens < 1 or max_output_tokens > 200_000:
        raise ValueError("ai.max_output_tokens must be between 1 and 200000")
    if not isinstance(config.ai.require_ai, bool):
        raise ValueError("ai.require_ai must be true or false")

    if not isinstance(config.tests.generate, bool) or not isinstance(config.tests.allow_browser, bool):
        raise ValueError("tests.generate and tests.allow_browser must be true or false")
    if not isinstance(config.tests.output_dir, str) or not config.tests.output_dir.strip():
        raise ValueError("tests.output_dir must be a non-empty relative path")
    output = Path(config.tests.output_dir)
    if output.is_absolute() or ".." in output.parts:
        raise ValueError("tests.output_dir must stay inside the analyzed repository")
