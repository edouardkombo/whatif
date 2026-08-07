import subprocess
from pathlib import Path

from whatif_core.util.git import collect_changes


def _git(root: Path, *args: str):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True)


def test_collect_changes_includes_worktree_and_untracked(tmp_path: Path):
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "app.py").write_text("x = 1\n")
    _git(tmp_path, "add", "app.py")
    _git(tmp_path, "commit", "-m", "first")
    (tmp_path / "app.py").write_text("x = 2\n")
    _git(tmp_path, "add", "app.py")
    _git(tmp_path, "commit", "-m", "second")
    (tmp_path / "app.py").write_text("x = 3\n")
    (tmp_path / "new.py").write_text("y = 1\n")

    change = collect_changes(tmp_path)
    assert change.source == "git_worktree"
    assert "app.py" in change.changed_files
    assert "new.py" in change.changed_files


def test_collect_changes_from_git_subdirectory_returns_subdir_relative_paths(tmp_path: Path):
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    service = tmp_path / "service"
    service.mkdir()
    (service / "api.py").write_text("x = 1\n")
    (tmp_path / "outside.py").write_text("outside = 1\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "first")
    (service / "api.py").write_text("x = 2\n")
    (tmp_path / "outside.py").write_text("outside = 2\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "second")
    (service / "api.py").write_text("x = 3\n")
    (service / "new.py").write_text("y = 1\n")

    change = collect_changes(service)
    assert "api.py" in change.changed_files
    assert "new.py" in change.changed_files
    assert all(not item.startswith("service/") for item in change.changed_files)
    assert "outside.py" not in change.changed_files
