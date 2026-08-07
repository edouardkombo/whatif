from __future__ import annotations

import json
from pathlib import Path

from whatif_core.models import AnalysisReport, Testability


def write_json_report(report: AnalysisReport, root: Path) -> Path:
    out_dir = root / ".whatif"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.json"
    path.write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def _evidence_line(file: str, start: int | None, end: int | None) -> str:
    if start and end and end != start:
        return f"`{file}:{start}-{end}`"
    if start:
        return f"`{file}:{start}`"
    return f"`{file}`"


def write_markdown_report(report: AnalysisReport, root: Path) -> Path:
    out_dir = root / ".whatif"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.md"
    lines: list[str] = [
        "# WhatIF Report",
        "",
        "> Adversarial requirements and regression analysis. Findings are hypotheses grounded in repository evidence, not proof of defects.",
        "",
        f"- **Root:** `{report.root}`",
        f"- **Generated:** {report.generated_at}",
        f"- **AI provider:** `{report.provider}`" + (f" / `{report.model}`" if report.model else ""),
        f"- **Privacy mode:** {report.privacy}",
        f"- **Files scanned:** {report.stats.files_scanned}",
        f"- **Changed anchors:** {report.stats.changed_files}",
        f"- **Blast-radius files:** {report.stats.impacted_files}",
        f"- **Existing tests inspected:** {report.stats.existing_tests}",
        f"- **QScript contracts detected:** {report.stats.qscript_contracts}",
        f"- **Scenarios:** {report.stats.scenarios}",
        f"- **Validated executable pytest probes:** {report.stats.executable_tests}",
        "",
    ]

    if report.qscript_contracts:
        lines.extend([
            "## Explicit QScript coverage detected",
            "",
            "QScript is read only as optional coverage evidence. WhatIF does not require or generate QScript.",
            "",
        ])
        for contract in report.qscript_contracts:
            lines.append(
                f"- `{contract.file}` · **{contract.test_name}** · actions: {', '.join(contract.actions) or 'n/a'} · assertions: {len(contract.assertions)}"
            )
        lines.append("")

    lines.extend(["## Findings", ""])
    if not report.scenarios:
        lines.extend([
            "No grounded scenarios were produced. This is **not** proof that the change is risk-free.",
            "",
        ])

    for scenario in report.scenarios:
        lines.extend([
            f"### {scenario.id} · {scenario.impact.value.upper()} · {scenario.type.value}",
            "",
            f"**{scenario.title}**",
            "",
            f"**What if:** {scenario.what_if}",
            "",
            f"**Consequence:** {scenario.consequence}",
            "",
            f"**Affected behavior:** {scenario.affected_behavior or 'Not isolated'}",
            "",
            f"**Confidence:** {scenario.confidence:.0%}",
            "",
            f"**Testability:** `{scenario.testability.value}`",
            "",
        ])
        if scenario.why_not_covered:
            lines.extend([f"**Why existing coverage may miss it:** {scenario.why_not_covered}", ""])
        if scenario.suggested_action:
            lines.extend([f"**Suggested action:** {scenario.suggested_action}", ""])
        if scenario.evidence:
            lines.append("**Evidence:**")
            for evidence in scenario.evidence:
                relation = f" · {evidence.relation}" if evidence.relation else ""
                lines.append(f"- {_evidence_line(evidence.file, evidence.line_start, evidence.line_end)}{relation}")
                if evidence.excerpt:
                    excerpt = evidence.excerpt.replace("```", "'''" )[:800]
                    lines.extend(["", "```text", excerpt, "```"])
            lines.append("")
        if scenario.test_plan:
            plan = scenario.test_plan
            lines.extend([
                f"**Structured test plan:** `{plan.strategy.value}` · {plan.title}",
                "",
            ])
            if scenario.testability != Testability.AUTO:
                lines.append("This plan is **review-only** until it passes WhatIF's execution validator.")
                lines.append("")
        lines.extend([f"_Source: `{scenario.source}`_", "", "---", ""])

    if report.notes:
        lines.extend(["## Analysis notes", ""])
        lines.extend(f"- {note}" for note in report.notes)
        lines.append("")

    lines.extend([
        "## Interpretation",
        "",
        "A WhatIF finding is a release question, not an accusation. High-confidence evidence should be triaged first. `auto` findings may have generated pytest probes; other findings need developer/QA judgment before they become executable tests.",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
