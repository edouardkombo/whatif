from __future__ import annotations

import ast
import re
from pathlib import Path

from whatif_core.config import IngestConfig
from whatif_core.models import FileRecord
from whatif_core.util.files import language_for, relative_posix, safe_read_text, should_include

_JS_IMPORT_RE = re.compile(
    r"(?:from\s+|require\(\s*|import\s+)(?:[\w*{},\s]+\s+from\s+)?['\"]([^'\"]+)['\"]"
)
_GO_IMPORT_RE = re.compile(r'^\s*(?:import\s+)?["`]([^"`]+)["`]', re.MULTILINE)
_JAVA_IMPORT_RE = re.compile(r"^\s*import\s+([\w.]+);", re.MULTILINE)
_SYMBOL_RE = re.compile(r"\b(?:class|def|function|interface|type|struct|enum)\s+([A-Za-z_][A-Za-z0-9_]*)")


def _python_metadata(content: str) -> tuple[list[str], list[str]]:
    imports: list[str] = []
    symbols: list[str] = []
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return imports, symbols
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            symbols.append(node.name)
    return sorted(set(imports)), sorted(set(symbols))


def _generic_metadata(language: str, content: str) -> tuple[list[str], list[str]]:
    imports: list[str] = []
    if language in {"javascript", "typescript"}:
        imports = _JS_IMPORT_RE.findall(content)
    elif language == "go":
        imports = _GO_IMPORT_RE.findall(content)
    elif language in {"java", "kotlin"}:
        imports = _JAVA_IMPORT_RE.findall(content)
    symbols = _SYMBOL_RE.findall(content)
    return sorted(set(imports)), sorted(set(symbols))


def scan_repository(
    root: Path,
    config: IngestConfig,
    max_file_bytes: int,
    changed_files: set[str] | None = None,
) -> list[FileRecord]:
    changed_files = changed_files or set()
    records: list[FileRecord] = []
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            if not should_include(path, root, config.include, config.exclude):
                continue
            content = safe_read_text(path, max_file_bytes)
        except (OSError, ValueError):
            continue
        rel = relative_posix(path, root)
        language = language_for(path)
        if language == "python":
            imports, symbols = _python_metadata(content)
        else:
            imports, symbols = _generic_metadata(language, content)
        lowered = rel.lower()
        is_test = (
            "/tests/" in f"/{lowered}"
            or lowered.startswith("tests/")
            or path.name.startswith("test_")
            or ".spec." in path.name
            or ".test." in path.name
        )
        records.append(
            FileRecord(
                path=rel,
                language=language,
                size=path.stat().st_size,
                content=content,
                is_changed=rel in changed_files,
                is_test=is_test,
                is_qscript=language == "qscript",
                imports=imports,
                symbols=symbols,
            )
        )
    return sorted(records, key=lambda item: item.path)
