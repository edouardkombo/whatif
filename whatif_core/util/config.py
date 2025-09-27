import os, sys, tomllib
from pathlib import Path

_DEFAULT = {
    "ingest": {"include": ["**/*.py", "**/*.md", "**/*.yaml", "**/*.json"], "exclude": ["**/.git/**", "**/node_modules/**"]},
    "parse": {"languages": ["python", "markdown", "yaml", "json"], "min_sentence_len": 12},
    "merge": {"namespace_policy": "strict"},
    "laws": {"enabled": ["identity", "non_contradiction", "excluded_middle"], "max_cnf_vars": 30},
    "llm": {"provider": "ollama", "model": "llama3.1:8b-instruct", "temperature": 0, "top_p": 1, "max_tokens": 1024, "seed": 42, "timeout_seconds": 30, "stream": False},
}

def _find_upwards(filename: str, start: Path) -> Path | None:
    cur = start.resolve()
    root = cur.anchor
    while True:
        candidate = cur / filename
        if candidate.exists():
            return candidate
        if str(cur) == root:
            return None
        cur = cur.parent

def load_config(path: str | None = None) -> dict:
    # 1) explicit param
    if path:
        p = Path(path)
        if p.exists():
            with open(p, "rb") as f:
                return tomllib.load(f)
        raise FileNotFoundError(f"Config not found: {p}")

    # 2) env override
    env_path = os.getenv("WHATIF_CONFIG")
    if env_path:
        p = Path(env_path)
        if p.exists():
            with open(p, "rb") as f:
                return tomllib.load(f)
        raise FileNotFoundError(f"WHATIF_CONFIG points to a missing file: {p}")

    # 3) search upwards from CWD
    found = _find_upwards("whatif.toml", Path.cwd())
    if found:
        with open(found, "rb") as f:
            return tomllib.load(f)

    # 4) fallback defaults
    return _DEFAULT

