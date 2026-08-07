from pathlib import Path

from whatif_core.analysis.engine import analyze_repository
from whatif_core.config import WhatIfConfig
from whatif_core.llm.providers.disabled import DisabledProvider


def test_engine_runs_without_ai_and_finds_repository_risk(tmp_path: Path):
    (tmp_path / "user.py").write_text(
        'from pydantic import BaseModel\nclass User(BaseModel):\n    email: str | None = None\n'
    )
    (tmp_path / "auth.py").write_text('from user import User\ndef login(u: User): return u.email.lower()\n')
    config = WhatIfConfig()
    config.ai.provider = "none"
    config.analysis.max_findings = 10

    report = analyze_repository(tmp_path, config, DisabledProvider())
    assert report.stats.files_scanned == 2
    assert report.provider == "none"
    assert report.scenarios
    assert any(s.type.value in {"compatibility", "regression"} for s in report.scenarios)
