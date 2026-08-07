from __future__ import annotations

import os
import subprocess
from pathlib import Path

from whatif_core.models import ChangeSet


def _run_git(root: Path, args: list[str], timeout: int = 20) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def is_git_repo(root: Path) -> bool:
    result = _run_git(root, ["rev-parse", "--is-inside-work-tree"])
    return result.returncode == 0 and result.stdout.strip() == "true"


def _git_prefix(root: Path) -> str:
    result = _run_git(root, ["rev-parse", "--show-prefix"])
    if result.returncode != 0:
        return ""
    return result.stdout.strip().replace("\\", "/").strip("/")


def _relative_to_analysis_root(path: str, prefix: str) -> str | None:
    path = path.strip().replace("\\", "/")
    if not path:
        return None
    if not prefix:
        return path
    normalized_prefix = prefix.rstrip("/") + "/"
    if path.startswith(normalized_prefix):
        return path[len(normalized_prefix) :]
    # With a pathspec scoped to the analysis root, Git may already render paths
    # relative to the current -C directory. Those are safe to keep as-is.
    if not path.startswith("../"):
        return path
    return None


def resolve_base_ref(root: Path, explicit: str = "") -> str | None:
    if explicit:
        return explicit
    github_base = os.getenv("GITHUB_BASE_REF", "").strip()
    if github_base:
        for candidate in (f"origin/{github_base}", github_base):
            if _run_git(root, ["rev-parse", "--verify", candidate]).returncode == 0:
                return candidate
    if _run_git(root, ["rev-parse", "--verify", "HEAD~1"]).returncode == 0:
        return "HEAD~1"
    return None


def collect_changes(root: Path, base_ref: str = "", head_ref: str = "HEAD") -> ChangeSet:
    if not is_git_repo(root):
        return ChangeSet(base_ref=None, head_ref=head_ref, source="not_git")

    base = resolve_base_ref(root, base_ref)
    if not base:
        return ChangeSet(base_ref=None, head_ref=head_ref, source="git_no_base")

    prefix = _git_prefix(root)
    status_result = _run_git(root, ["status", "--porcelain", "--untracked-files=all", "--", "."])
    dirty = status_result.returncode == 0 and bool(status_result.stdout.strip())

    if dirty and head_ref == "HEAD":
        name_args = ["diff", "--name-only", "--diff-filter=ACMR", base, "--", "."]
        diff_args = ["diff", "--unified=2", "--no-ext-diff", base, "--", "."]
        source = "git_worktree"
    else:
        name_args = ["diff", "--name-only", "--diff-filter=ACMR", base, head_ref, "--", "."]
        diff_args = ["diff", "--unified=2", "--no-ext-diff", base, head_ref, "--", "."]
        source = "git"

    name_result = _run_git(root, name_args)
    diff_result = _run_git(root, diff_args, timeout=30)
    if name_result.returncode != 0:
        return ChangeSet(base_ref=base, head_ref=head_ref, source="git_error")

    changed: set[str] = set()
    for raw in name_result.stdout.splitlines():
        rel = _relative_to_analysis_root(raw, prefix)
        if rel:
            changed.add(rel)

    if dirty:
        for raw in status_result.stdout.splitlines():
            if raw.startswith("?? "):
                untracked = raw[3:].strip()
                rel = _relative_to_analysis_root(untracked, prefix)
                if rel:
                    changed.add(rel)

    return ChangeSet(
        base_ref=base,
        head_ref=head_ref,
        changed_files=sorted(changed),
        diff_text=diff_result.stdout[:200_000] if diff_result.returncode == 0 else "",
        source=source,
    )
