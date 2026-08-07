from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path


def run_generated_tests(path: Path, pytest_args: list[str] | None = None) -> int:
    if importlib.util.find_spec("pytest") is None:
        raise RuntimeError("pytest is not installed. Install WhatIF with: pip install 'whatif[test]' or pip install -e '.[test]'")
    if not path.exists():
        raise FileNotFoundError(f"Generated test path does not exist: {path}")
    command = [sys.executable, "-m", "pytest", str(path), *(pytest_args or [])]
    result = subprocess.run(command, check=False)
    return result.returncode
