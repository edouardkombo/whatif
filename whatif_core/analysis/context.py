from __future__ import annotations

from whatif_core.models import BlastRadius, ChangeSet, FileRecord, QScriptContract
from whatif_core.util.redact import redact_secrets


def build_ai_context(
    records: list[FileRecord],
    changes: ChangeSet,
    blast: BlastRadius,
    qscripts: list[QScriptContract],
    max_chars: int,
) -> str:
    by_path = {record.path: record for record in records}
    ordered_paths: list[str] = []
    for group in (
        blast.changed_files,
        blast.impacted_files,
        [r.path for r in records if r.is_test],
        [r.path for r in records if r.is_qscript],
    ):
        for path in group:
            if path not in ordered_paths and path in by_path:
                ordered_paths.append(path)

    chunks: list[str] = []
    if changes.diff_text:
        chunks.append("## GIT DIFF\n" + redact_secrets(changes.diff_text[:60_000]))
    if qscripts:
        lines = ["## QSCRIPT COVERAGE (evidence only; do not generate QScript)"]
        for contract in qscripts[:30]:
            lines.append(
                f"- {contract.file} :: {contract.test_name}; actions={contract.actions}; assertions={contract.assertions}"
            )
        chunks.append(redact_secrets("\n".join(lines)))

    if blast.relations:
        lines = ["## BLAST-RADIUS RELATIONS"]
        for path, relations in sorted(blast.relations.items()):
            for relation in relations[:8]:
                lines.append(f"- {path}: {relation}")
        chunks.append("\n".join(lines))

    budget = max_chars - sum(len(chunk) for chunk in chunks)
    for path in ordered_paths:
        if budget <= 0:
            break
        record = by_path[path]
        per_file = 14_000 if record.is_changed else 7_000
        numbered = "\n".join(
            f"{index:05d}: {line}" for index, line in enumerate(record.content.splitlines(), 1)
        )
        excerpt = redact_secrets(numbered[: min(per_file, budget)])
        chunk = f"## FILE {path} [{record.language}] changed={record.is_changed} test={record.is_test}\n{excerpt}"
        chunks.append(chunk)
        budget -= len(chunk)
    return "\n\n".join(chunks)[:max_chars]
