from __future__ import annotations

import json
import re

from whatif_core.models import FileRecord, QScriptContract, Scenario, TestStrategy, Testability
from whatif_core.util.files import line_excerpt

_ALLOWED_HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
_ALLOWED_BROWSER_ACTIONS = {"goto", "click", "fill", "press"}
_ALLOWED_BROWSER_ASSERTIONS = {"visible", "text", "url_contains"}
_ROUTE_LITERAL_RE = re.compile(r"[\"'](/[^\"'\s]{0,300})[\"']")
_SENSITIVE_HEADERS = {"authorization", "proxy-authorization", "x-api-key", "api-key"}


def _observed_paths(records: list[FileRecord], qscripts: list[QScriptContract]) -> set[str]:
    paths: set[str] = set()
    for record in records:
        for match in _ROUTE_LITERAL_RE.finditer(record.content):
            value = match.group(1)
            if value.startswith("/") and not value.startswith("//"):
                paths.add(value)
    for contract in qscripts:
        for action in contract.actions:
            parts = action.split(maxsplit=1)
            if len(parts) == 2:
                candidate = parts[1].strip().strip('"\'')
                if candidate.startswith("/"):
                    paths.add(candidate)
    return paths


def _path_is_observed(path: str, observed: set[str]) -> bool:
    if path in observed:
        return True
    static = re.split(r"[{:]", path, maxsplit=1)[0].rstrip("/")
    return bool(static) and any(
        candidate.startswith(static) or static.startswith(candidate.rstrip("/"))
        for candidate in observed
    )


def _normalize_ws(value: str) -> str:
    return " ".join(value.split())


def _ground_ai_evidence(scenario: Scenario, by_path: dict[str, FileRecord]) -> None:
    """Replace model-supplied excerpts with repository text and reject fake line anchors."""
    if not scenario.source.startswith("ai:"):
        return
    grounded = []
    weak_anchor = False
    for evidence in scenario.evidence:
        record = by_path.get(evidence.file)
        if not record:
            continue
        lines = record.content.splitlines()
        if evidence.line_start is not None and 1 <= evidence.line_start <= max(1, len(lines)):
            end = evidence.line_end or evidence.line_start
            end = max(evidence.line_start, min(end, len(lines)))
            evidence.line_end = end
            evidence.excerpt = "\n".join(lines[evidence.line_start - 1 : end])[:900]
            grounded.append(evidence)
            continue

        supplied = _normalize_ws(evidence.excerpt)
        content = _normalize_ws(record.content)
        if supplied and len(supplied) >= 20 and supplied[:120] in content:
            grounded.append(evidence)
            continue

        # The file exists, but the model did not provide a verifiable location/quote.
        evidence.line_start = None
        evidence.line_end = None
        evidence.excerpt = line_excerpt(record.content, None)[:500]
        grounded.append(evidence)
        weak_anchor = True

    scenario.evidence = grounded
    if weak_anchor:
        scenario.confidence = min(scenario.confidence, 0.65)
        if scenario.testability == Testability.AUTO:
            scenario.testability = Testability.SEMI_AUTO
            if scenario.test_plan:
                scenario.test_plan.notes.append(
                    "Auto execution was disabled because the AI evidence location could not be verified exactly."
                )


def _scenario_authority_text(scenario: Scenario, qscripts: list[QScriptContract]) -> str:
    # Only grounded evidence excerpts and explicit QScript assertions are allowed to
    # authorize concrete expected values. A random "200" elsewhere in a large file
    # must not accidentally validate an invented assertion.
    parts = [evidence.excerpt for evidence in scenario.evidence if evidence.excerpt]
    plan_path = scenario.test_plan.path if scenario.test_plan else None
    if plan_path:
        for contract in qscripts:
            if any(plan_path in action for action in contract.actions):
                parts.extend(contract.assertions)
    return "\n".join(parts).lower()


def _expected_value_is_grounded(value: object, authority: str) -> bool:
    if value is None:
        return False
    candidates = {str(value).lower()}
    try:
        candidates.add(json.dumps(value, sort_keys=True).lower())
    except TypeError:
        pass
    return any(candidate and candidate in authority for candidate in candidates)


def _headers_are_safe(headers: dict[str, str]) -> bool:
    for key, value in headers.items():
        if key.lower() in _SENSITIVE_HEADERS:
            if not (isinstance(value, str) and value.startswith("${") and value.endswith("}")):
                return False
    return True


def validate_scenarios(
    scenarios: list[Scenario],
    records: list[FileRecord],
    qscripts: list[QScriptContract],
    allow_browser: bool,
) -> list[Scenario]:
    by_path = {record.path: record for record in records}
    known_files = set(by_path)
    observed = _observed_paths(records, qscripts)

    for scenario in scenarios:
        scenario.evidence = [item for item in scenario.evidence if item.file in known_files]
        _ground_ai_evidence(scenario, by_path)
        if not scenario.evidence:
            scenario.confidence = min(scenario.confidence, 0.5)
            scenario.testability = Testability.INSUFFICIENT_EVIDENCE
            scenario.test_plan = None
            continue

        plan = scenario.test_plan
        if scenario.testability != Testability.AUTO or plan is None:
            continue

        authority = _scenario_authority_text(scenario, qscripts)
        valid = False
        if plan.strategy == TestStrategy.HTTP:
            status_grounded = (
                plan.expected_status is not None and str(plan.expected_status).lower() in authority
            )
            json_grounded = bool(plan.expected_json) and all(
                _expected_value_is_grounded(value, authority)
                or path.rsplit(".", 1)[-1].lower() in authority
                for path, value in plan.expected_json.items()
            )
            valid = (
                bool(plan.method)
                and plan.method in _ALLOWED_HTTP_METHODS
                and bool(plan.path)
                and plan.path.startswith("/")
                and not plan.path.startswith("//")
                and _path_is_observed(plan.path, observed)
                and _headers_are_safe(plan.headers)
                and (status_grounded or json_grounded)
            )
        elif plan.strategy == TestStrategy.BROWSER and allow_browser:
            def browser_action_is_safe(action) -> bool:
                if action.action not in _ALLOWED_BROWSER_ACTIONS:
                    return False
                if action.action == "goto":
                    destination = (action.target or action.value).strip()
                    return (
                        destination.startswith("/")
                        and not destination.startswith("//")
                        and _path_is_observed(destination, observed)
                    )
                if not action.target:
                    return False
                return action.target.lower() in authority

            action_ok = all(browser_action_is_safe(action) for action in plan.actions)
            assertions_ok = bool(plan.assertions) and all(
                assertion.kind in _ALLOWED_BROWSER_ASSERTIONS
                and (
                    not assertion.target
                    or assertion.target.lower() in authority
                    or _expected_value_is_grounded(assertion.expected, authority)
                )
                for assertion in plan.assertions
            )
            valid = (
                bool(plan.path)
                and plan.path.startswith("/")
                and not plan.path.startswith("//")
                and _path_is_observed(plan.path, observed)
                and action_ok
                and assertions_ok
            )
        else:
            # Arbitrary AI-generated Python and shell commands are never auto-executable.
            valid = False

        if not valid:
            scenario.testability = Testability.SEMI_AUTO
            plan.notes.append(
                "WhatIF downgraded this plan because its path/assertion/credential handling did not have enough repository authority for automatic execution."
            )
    return scenarios
