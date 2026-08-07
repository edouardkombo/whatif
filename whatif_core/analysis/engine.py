from __future__ import annotations

import logging
from pathlib import Path

from whatif_core.analysis.ai import generate_ai_scenarios
from whatif_core.analysis.context import build_ai_context
from whatif_core.analysis.dependency import build_blast_radius
from whatif_core.analysis.heuristics import generate_deterministic_scenarios
from whatif_core.analysis.ingest import scan_repository
from whatif_core.analysis.qscript import parse_qscript
from whatif_core.analysis.validate import validate_scenarios
from whatif_core.config import WhatIfConfig
from whatif_core.llm.base import ReasoningProvider
from whatif_core.models import AnalysisReport, AnalysisStats, Scenario, Testability
from whatif_core.util.git import collect_changes

logger = logging.getLogger("whatif.engine")


def _dedupe_scenarios(scenarios: list[Scenario], limit: int) -> list[Scenario]:
    ranked = sorted(
        scenarios,
        key=lambda item: (
            {"critical": 4, "high": 3, "medium": 2, "low": 1}[item.impact.value],
            item.confidence,
            1 if item.source.startswith("ai:") else 0,
        ),
        reverse=True,
    )
    selected: list[Scenario] = []
    fingerprints: set[str] = set()
    for scenario in ranked:
        words = [word for word in scenario.title.lower().split() if len(word) > 3]
        fingerprint = " ".join(words[:8])
        if fingerprint in fingerprints:
            continue
        fingerprints.add(fingerprint)
        selected.append(scenario)
        if len(selected) >= limit:
            break
    for index, scenario in enumerate(selected, 1):
        scenario.id = f"WHATIF-{index:03d}"
    return selected


def analyze_repository(root: Path, config: WhatIfConfig, provider: ReasoningProvider) -> AnalysisReport:
    root = root.resolve()
    changes = collect_changes(root, config.analysis.base_ref, config.analysis.head_ref)

    # If a Git base cannot be resolved, all scanned source files become analysis anchors.
    initial_changed = set(changes.changed_files)
    records = scan_repository(root, config.ingest, config.analysis.max_file_bytes, initial_changed)
    if not changes.changed_files:
        fallback = [record.path for record in records if not record.is_test and not record.is_qscript]
        changes.changed_files = fallback
        changes.source += "+all_files"
        changed = set(fallback)
        for record in records:
            record.is_changed = record.path in changed

    blast = build_blast_radius(records, changes.changed_files, config.analysis.blast_radius_depth)
    qscripts = parse_qscript(records)

    deterministic = generate_deterministic_scenarios(
        records, blast, max_findings=config.analysis.max_findings
    )

    notes: list[str] = []
    ai_scenarios: list[Scenario] = []
    if provider.name != "none":
        context = build_ai_context(
            records,
            changes,
            blast,
            qscripts,
            config.analysis.max_context_chars,
        )
        ai_scenarios, ai_notes = generate_ai_scenarios(
            provider,
            context,
            max_findings=config.analysis.max_findings,
            retries=config.ai.retries,
        )
        notes.extend(ai_notes)
        if ai_notes and config.ai.require_ai:
            raise RuntimeError(ai_notes[0])

    scenarios = _dedupe_scenarios(
        [*ai_scenarios, *deterministic], config.analysis.max_findings
    )
    scenarios = validate_scenarios(scenarios, records, qscripts, config.tests.allow_browser)

    stats = AnalysisStats(
        files_scanned=len(records),
        changed_files=len(blast.changed_files),
        impacted_files=len(blast.impacted_files),
        qscript_contracts=len(qscripts),
        existing_tests=sum(1 for record in records if record.is_test),
        scenarios=len(scenarios),
        executable_tests=sum(1 for item in scenarios if item.testability == Testability.AUTO),
    )

    privacy = "local" if provider.privacy == "local" else "hosted: repository context may leave this machine"
    return AnalysisReport(
        root=str(root),
        provider=provider.name,
        model=provider.model,
        privacy=privacy,
        changes=changes,
        blast_radius=blast,
        qscript_contracts=qscripts,
        scenarios=scenarios,
        stats=stats,
        notes=notes,
    )
