from pathlib import Path

import pytest

from whatif_core.analysis.ingest import scan_repository
from whatif_core.config import IngestConfig


def test_scanner_does_not_follow_symlinks_outside_repository(tmp_path: Path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside-secret.py"
    outside.write_text('API_KEY = "do-not-read-me"\n')
    link = tmp_path / "linked.py"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable on this platform")
    records = scan_repository(tmp_path, IngestConfig(), 250_000)
    assert all(record.path != "linked.py" for record in records)
    assert all("do-not-read-me" not in record.content for record in records)
