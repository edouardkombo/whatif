from __future__ import annotations

import logging
import time

from pydantic import BaseModel, Field, ValidationError

from whatif_core.llm.base import ProviderError, ReasoningProvider
from whatif_core.llm.jsonutil import extract_json
from whatif_core.models import Scenario

logger = logging.getLogger("whatif.ai")


class ScenarioEnvelope(BaseModel):
    scenarios: list[Scenario] = Field(default_factory=list)


SYSTEM_PROMPT = """You are WhatIF V2, an adversarial requirements and regression analysis engine.

Your job is NOT to summarize the feature. Discover:
1. failure cases the explicit acceptance criteria or tests may have forgotten; and
2. existing behavior outside the changed feature that the change may accidentally break.

Hard rules:
- Evidence before imagination. Every finding must cite one or more real file paths present in the supplied context.
- Never invent endpoints, classes, files, database tables, UI elements, or behavior not supported by evidence.
- QScript is coverage evidence only. Do not generate QScript and do not treat QScript as a runtime dependency.
- Prefer blast-radius regressions over generic edge-case brainstorming when dependency evidence exists.
- Distinguish testability honestly. Use AUTO only when the supplied evidence is sufficient to describe a concrete HTTP or browser probe with a deterministic assertion.
- If evidence is incomplete, use semi_auto, manual, architectural, or insufficient_evidence.
- A test plan must be structured data, never arbitrary source code or shell script.
- Keep findings non-duplicative and prioritize high-impact/high-confidence risks.
- Return JSON matching the requested schema.
"""


def _user_prompt(context: str, max_findings: int) -> str:
    return f"""Analyze the repository context below. Produce at most {max_findings} grounded WhatIF scenarios.

For AUTO HTTP plans:
- strategy=http
- provide method, path, expected_status and/or expected_json
- path must be an observed endpoint or directly supported by a supplied contract/spec

For AUTO browser plans:
- strategy=browser
- path must be observed or directly supported
- actions may only use: goto, click, fill, press
- assertions may only use: visible, text, url_contains

Do not mark Python or CLI plans AUTO. Those require developer review.

REPOSITORY CONTEXT
==================
{context}
"""


def generate_ai_scenarios(
    provider: ReasoningProvider,
    context: str,
    max_findings: int,
    retries: int,
) -> tuple[list[Scenario], list[str]]:
    if provider.name == "none":
        return [], []
    schema = ScenarioEnvelope.model_json_schema()
    notes: list[str] = []
    last_error = ""
    for attempt in range(retries + 1):
        try:
            raw = provider.generate_json(SYSTEM_PROMPT, _user_prompt(context, max_findings), schema)
            parsed = extract_json(raw)
            envelope = ScenarioEnvelope.model_validate(parsed)
            scenarios = envelope.scenarios[:max_findings]
            for scenario in scenarios:
                scenario.source = f"ai:{provider.name}"
            return scenarios, notes
        except (ProviderError, ValidationError, ValueError) as exc:
            last_error = str(exc)
            logger.warning("AI analysis attempt %s failed: %s", attempt + 1, exc)
            if attempt < retries:
                time.sleep(min(2**attempt, 4))
    notes.append(f"AI analysis unavailable: {last_error}. Deterministic findings were retained.")
    return [], notes
