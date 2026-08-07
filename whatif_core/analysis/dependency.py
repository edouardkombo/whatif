from __future__ import annotations

import posixpath
from collections import defaultdict, deque
from pathlib import Path

from whatif_core.models import BlastRadius, FileRecord


def _python_module_candidates(path: str) -> set[str]:
    p = Path(path)
    if p.suffix != ".py":
        return set()
    no_suffix = p.with_suffix("").as_posix()
    candidates = {no_suffix.replace("/", ".")}
    if p.name == "__init__.py":
        candidates.add(p.parent.as_posix().replace("/", "."))
    candidates.add(p.stem)
    return {candidate.strip(".") for candidate in candidates if candidate.strip(".")}


def _resolve_relative_import(import_name: str, source_path: str, known_paths: set[str]) -> str | None:
    source = Path(source_path)
    if import_name.startswith("."):
        candidate = (source.parent / import_name).resolve()
        # resolve() is only used to normalize; it does not touch filesystem here meaningfully.
        candidate_text = candidate.as_posix()
        for known in known_paths:
            if known.endswith(candidate_text) or known.endswith(candidate_text + ".py"):
                return known
    return None


def build_blast_radius(
    records: list[FileRecord], changed_files: list[str], depth: int = 2
) -> BlastRadius:
    by_path = {record.path: record for record in records}
    known_paths = set(by_path)
    module_to_paths: dict[str, set[str]] = defaultdict(set)
    basename_to_paths: dict[str, set[str]] = defaultdict(set)

    for record in records:
        for module in _python_module_candidates(record.path):
            module_to_paths[module].add(record.path)
        basename_to_paths[Path(record.path).stem].add(record.path)

    reverse: dict[str, set[str]] = defaultdict(set)
    relation_text: dict[str, list[str]] = defaultdict(list)

    for record in records:
        for imported in record.imports:
            targets: set[str] = set()
            if record.language == "python":
                for module, paths in module_to_paths.items():
                    if imported == module or imported.startswith(module + ".") or module.startswith(imported + "."):
                        targets.update(paths)
                if imported.split(".")[-1] in basename_to_paths:
                    targets.update(basename_to_paths[imported.split(".")[-1]])
            elif record.language in {"javascript", "typescript"} and imported.startswith("."):
                source_parent = Path(record.path).parent
                base = (source_parent / imported).as_posix()
                for suffix in ("", ".js", ".jsx", ".ts", ".tsx", "/index.js", "/index.ts"):
                    candidate = f"{base}{suffix}"
                    normalized = posixpath.normpath(candidate)
                    if normalized in known_paths:
                        targets.add(normalized)
            else:
                leaf = imported.rsplit("/", 1)[-1].rsplit(".", 1)[-1]
                targets.update(basename_to_paths.get(leaf, set()))

            for target in targets:
                if target == record.path:
                    continue
                reverse[target].add(record.path)
                relation_text[target].append(f"{record.path} imports/references {imported}")

    impacted: set[str] = set()
    queue: deque[tuple[str, int]] = deque((path, 0) for path in changed_files if path in by_path)
    seen = set(changed_files)
    while queue:
        current, level = queue.popleft()
        if level >= max(0, depth):
            continue
        for dependent in reverse.get(current, set()):
            if dependent in seen:
                continue
            seen.add(dependent)
            impacted.add(dependent)
            queue.append((dependent, level + 1))

    relations = {
        path: sorted(set(relation_text.get(path, [])))
        for path in changed_files
        if relation_text.get(path)
    }
    for path in impacted:
        direct = []
        for target, dependents in reverse.items():
            if path in dependents:
                direct.append(f"{path} depends on {target}")
        if direct:
            relations[path] = sorted(set(direct))

    return BlastRadius(
        changed_files=sorted(path for path in changed_files if path in by_path),
        impacted_files=sorted(impacted),
        relations=relations,
    )
