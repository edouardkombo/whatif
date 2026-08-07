from pathlib import Path

import pytest

from whatif_core.config import load_config


def test_malformed_config_types_fail_cleanly(tmp_path: Path):
    (tmp_path / "whatif.toml").write_text('[ingest]\ninclude = "*.py"\n')
    with pytest.raises(ValueError, match="ingest.include"):
        load_config(tmp_path)


def test_invalid_ai_token_budget_is_rejected(tmp_path: Path):
    (tmp_path / "whatif.toml").write_text('[ai]\nmax_output_tokens = -1\n')
    with pytest.raises(ValueError, match="max_output_tokens"):
        load_config(tmp_path)
