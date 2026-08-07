from __future__ import annotations

import fnmatch
from pathlib import Path


LANGUAGE_BY_SUFFIX = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".ts": "typescript",
    ".tsx": "typescript", ".go": "go", ".java": "java", ".kt": "kotlin", ".php": "php",
    ".rb": "ruby", ".cs": "csharp", ".rs": "rust", ".sql": "sql", ".graphql": "graphql",
    ".gql": "graphql", ".md": "markdown", ".rst": "rst", ".txt": "text", ".json": "json",
    ".yaml": "yaml", ".yml": "yaml", ".toml": "toml", ".qscript": "qscript",
}


def language_for(path: Path) -> str:
    return LANGUAGE_BY_SUFFIX.get(path.suffix.lower(), "text")


def relative_posix(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _matches(path: str, patterns: list[str]) -> bool:
    candidates = {path, f"./{path}"}
    name = Path(path).name
    candidates.add(name)
    for pattern in patterns:
        if any(fnmatch.fnmatch(candidate, pattern) for candidate in candidates):
            return True
        if pattern.startswith("**/") and fnmatch.fnmatch(path, pattern[3:]):
            return True
    return False


def should_include(path: Path, root: Path, include: list[str], exclude: list[str]) -> bool:
    rel = relative_posix(path, root)
    if _matches(rel, exclude):
        return False
    return _matches(rel, include)


def safe_read_text(path: Path, max_bytes: int) -> str:
    size = path.stat().st_size
    if size > max_bytes:
        with path.open("rb") as handle:
            raw = handle.read(max_bytes)
        return raw.decode("utf-8", errors="replace") + "\n/* WhatIF: file truncated */\n"
    return path.read_text(encoding="utf-8", errors="replace")


def line_excerpt(content: str, line: int | None, radius: int = 2) -> str:
    if not content:
        return ""
    lines = content.splitlines()
    if not line:
        return "\n".join(lines[: min(5, len(lines))])[:700]
    start = max(0, line - radius - 1)
    end = min(len(lines), line + radius)
    return "\n".join(lines[start:end])[:700]
