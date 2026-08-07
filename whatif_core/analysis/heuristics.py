from __future__ import annotations

import re
from pathlib import Path

from whatif_core.models import (
    BlastRadius,
    Evidence,
    FileRecord,
    Impact,
    Scenario,
    ScenarioType,
    Testability,
)

_ROUTE_RE = re.compile(
    r"(?:@(?:app|router)\.(get|post|put|patch|delete)|\b(GET|POST|PUT|PATCH|DELETE)\s+[\"']?(/[^\s\"']*))",
    re.IGNORECASE,
)
_SCHEMA_HINT_RE = re.compile(r"\b(?:BaseModel|dataclass|schema|model|interface|type\s+\w+\s*=|CREATE\s+TABLE)\b", re.IGNORECASE)
_AUTH_HINT_RE = re.compile(r"\b(auth|login|token|permission|role|session|password|oauth|jwt)\b", re.IGNORECASE)
_WRITE_HINT_RE = re.compile(r"\b(POST|PUT|PATCH|DELETE|insert|update|delete|commit|save|create)\b", re.IGNORECASE)


def _record_map(records: list[FileRecord]) -> dict[str, FileRecord]:
    return {record.path: record for record in records}


def _evidence(record: FileRecord, relation: str) -> Evidence:
    excerpt = "\n".join(record.content.splitlines()[:8])[:650]
    return Evidence(file=record.path, excerpt=excerpt, relation=relation)


def generate_deterministic_scenarios(
    records: list[FileRecord], blast: BlastRadius, max_findings: int
) -> list[Scenario]:
    by_path = _record_map(records)
    scenarios: list[Scenario] = []

    for changed in blast.changed_files:
        record = by_path.get(changed)
        if not record:
            continue

        route_matches = list(_ROUTE_RE.finditer(record.content))
        if route_matches:
            scenarios.append(
                Scenario(
                    type=ScenarioType.FORGOTTEN_ACCEPTANCE,
                    title=f"Boundary and invalid-state coverage around {Path(changed).name}",
                    what_if="What if the changed endpoint receives missing, boundary, duplicate, or semantically invalid input that the feature contract does not cover?",
                    consequence="The happy path can pass while error semantics, validation, or state transitions remain undefined.",
                    affected_behavior=changed,
                    impact=Impact.MEDIUM,
                    confidence=0.72,
                    evidence=[_evidence(record, "changed file contains an HTTP route/action")],
                    suggested_action="Compare current tests/contracts with invalid, duplicate, retry, and boundary cases before release.",
                    testability=Testability.SEMI_AUTO,
                    source="deterministic",
                )
            )

        if _SCHEMA_HINT_RE.search(record.content):
            scenarios.append(
                Scenario(
                    type=ScenarioType.COMPATIBILITY,
                    title=f"Schema compatibility risk from {Path(changed).name}",
                    what_if="What if an existing caller, stored record, or older client still relies on the previous shape or required fields?",
                    consequence="The change may preserve the new feature while breaking consumers that were not part of the ticket.",
                    affected_behavior=changed,
                    impact=Impact.HIGH,
                    confidence=0.7,
                    evidence=[_evidence(record, "changed file contains schema/model signals")],
                    suggested_action="Inspect downstream consumers and add a compatibility regression where the old assumption is observable.",
                    testability=Testability.SEMI_AUTO,
                    source="deterministic",
                )
            )

        if _AUTH_HINT_RE.search(record.content):
            scenarios.append(
                Scenario(
                    type=ScenarioType.SECURITY,
                    title=f"Authorization/session assumption changed in {Path(changed).name}",
                    what_if="What if the change is exercised by an unauthenticated, expired, or authenticated-but-unauthorized caller?",
                    consequence="A feature-level test may pass while access control or session behaviour regresses.",
                    affected_behavior=changed,
                    impact=Impact.HIGH,
                    confidence=0.68,
                    evidence=[_evidence(record, "changed file contains authentication/authorization signals")],
                    suggested_action="Verify access-control and session invariants around the changed path.",
                    testability=Testability.SEMI_AUTO,
                    source="deterministic",
                )
            )

        if _WRITE_HINT_RE.search(record.content):
            scenarios.append(
                Scenario(
                    type=ScenarioType.RESILIENCE,
                    title=f"Retry/partial-failure risk around {Path(changed).name}",
                    what_if="What if the operation is retried, runs twice, or fails after only part of the state change succeeds?",
                    consequence="Duplicate effects, orphan state, or inconsistent cross-component behaviour may appear outside the happy path.",
                    affected_behavior=changed,
                    impact=Impact.HIGH,
                    confidence=0.66,
                    evidence=[_evidence(record, "changed file contains state-changing operation signals")],
                    suggested_action="Check idempotency and partial-failure behaviour where the operation crosses persistence or external boundaries.",
                    testability=Testability.SEMI_AUTO,
                    source="deterministic",
                )
            )

    for impacted in blast.impacted_files:
        record = by_path.get(impacted)
        if not record:
            continue
        relations = blast.relations.get(impacted, [])
        relation = relations[0] if relations else "impacted through repository dependency graph"
        scenarios.append(
            Scenario(
                type=ScenarioType.REGRESSION,
                title=f"Blast-radius regression in {impacted}",
                what_if=f"What if the changed dependency violates an assumption still made by {impacted}?",
                consequence="The new feature can work correctly while an existing consumer fails or changes behaviour.",
                affected_behavior=impacted,
                impact=Impact.HIGH if record.is_test is False else Impact.MEDIUM,
                confidence=0.75,
                evidence=[_evidence(record, relation)],
                suggested_action="Inspect this consumer against the changed interface/data assumption and preserve the intended existing behaviour with a regression test.",
                testability=Testability.SEMI_AUTO,
                source="deterministic",
            )
        )

    deduped: list[Scenario] = []
    seen: set[tuple[str, str]] = set()
    for scenario in scenarios:
        key = (scenario.type.value, scenario.title.lower())
        if key in seen:
            continue
        seen.add(key)
        deduped.append(scenario)
        if len(deduped) >= max_findings:
            break
    return deduped
