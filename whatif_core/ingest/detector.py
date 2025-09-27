from pathlib import Path
from fnmatch import fnmatch

# Folders we *always* skip
_ALWAYS_EXCLUDE_DIRS = {
    ".whatif", ".git", ".hg", ".svn",
    "node_modules", "__pycache__", ".idea", ".vscode",
    ".venv", "venv", ".mypy_cache", ".pytest_cache"
}

def _should_skip_dir(p: Path) -> bool:
    name = p.name
    if name in _ALWAYS_EXCLUDE_DIRS:
        return True
    # skip hidden directories like ".cache"
    if name.startswith("."):
        return True
    return False

def iter_files(root: Path, include_globs, exclude_globs):
    root = root.resolve()
    for p in root.rglob("*"):
        if p.is_dir():
            # rglob still yields dirs: skip quickly
            if _should_skip_dir(p):
                continue
            continue
        # do not read inside forbidden dirs
        parents = {parent.name for parent in p.parents}
        if parents & _ALWAYS_EXCLUDE_DIRS:
            continue
        if any(part.startswith(".") for part in p.parts if part not in (str(root),)):
            # any hidden subdir in path
            continue

        rel = str(p.relative_to(root))
        if any(fnmatch(rel, pat) for pat in exclude_globs):
            continue
        if any(fnmatch(rel, pat) for pat in include_globs):
            yield p

