from pathlib import Path

from click.testing import CliRunner

from cli.whatif import main


def test_cli_analyze_none_provider(tmp_path: Path):
    (tmp_path / "api.py").write_text('@app.get("/users")\ndef users(): return []\n')
    runner = CliRunner()
    result = runner.invoke(main, ["analyze", str(tmp_path), "--provider", "none", "--no-tests"])
    assert result.exit_code == 0, result.output
    assert (tmp_path / ".whatif" / "report.json").exists()
    assert (tmp_path / ".whatif" / "report.md").exists()


def test_cli_init(tmp_path: Path):
    runner = CliRunner()
    result = runner.invoke(main, ["init", str(tmp_path)])
    assert result.exit_code == 0, result.output
    text = (tmp_path / "whatif.toml").read_text()
    assert 'provider = "ollama"' in text


def test_hosted_provider_requires_explicit_opt_in(tmp_path: Path):
    (tmp_path / "api.py").write_text('@app.get("/users")\ndef users(): return []\n')
    (tmp_path / "whatif.toml").write_text('[ai]\nprovider = "openai"\nmodel = "example-model"\n')
    runner = CliRunner()
    result = runner.invoke(main, ["analyze", str(tmp_path), "--no-tests"])
    assert result.exit_code != 0
    assert "--allow-hosted" in result.output


def test_invalid_generated_test_output_cannot_escape_repository(tmp_path: Path):
    (tmp_path / "whatif.toml").write_text('[tests]\noutput_dir = "../../escape"\n')
    runner = CliRunner()
    result = runner.invoke(main, ["analyze", str(tmp_path), "--provider", "none"])
    assert result.exit_code != 0
    assert "must stay inside" in result.output
