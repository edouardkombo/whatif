from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from whatif_core import __version__
from whatif_core.analysis.engine import analyze_repository
from whatif_core.config import load_config, validate_config
from whatif_core.llm.factory import create_provider
from whatif_core.models import Impact
from whatif_core.render import write_json_report, write_markdown_report
from whatif_core.testing.generator import generate_pytest
from whatif_core.testing.runner import run_generated_tests
from whatif_core.util.logging import configure_logging

console = Console()


def _apply_overrides(config, provider, model, base, head, require_ai, no_tests):
    if provider is not None:
        config.ai.provider = provider
    if model is not None:
        config.ai.model = model
    if base is not None:
        config.analysis.base_ref = base
    if head is not None:
        config.analysis.head_ref = head
    if require_ai:
        config.ai.require_ai = True
    if no_tests:
        config.tests.generate = False


def _authorize_provider(reasoning, allow_hosted: bool) -> None:
    if reasoning.privacy != "hosted":
        return
    if allow_hosted or os.getenv("WHATIF_ALLOW_HOSTED") == "1":
        return
    raise click.ClickException(
        f"Provider '{reasoning.name}' may transmit repository context outside this machine. "
        "Re-run with --allow-hosted or set WHATIF_ALLOW_HOSTED=1 after reviewing the data boundary."
    )


def _print_summary(report, json_path: Path, md_path: Path, test_path: Path | None) -> None:
    table = Table(title="WhatIF V2")
    table.add_column("Signal")
    table.add_column("Value", justify="right")
    table.add_row("Files scanned", str(report.stats.files_scanned))
    table.add_row("Changed anchors", str(report.stats.changed_files))
    table.add_row("Blast-radius files", str(report.stats.impacted_files))
    table.add_row("Existing tests", str(report.stats.existing_tests))
    table.add_row("QScript contracts", str(report.stats.qscript_contracts))
    table.add_row("Scenarios", str(report.stats.scenarios))
    table.add_row("Executable pytest probes", str(report.stats.executable_tests))
    console.print(table)
    console.print(f"[bold]JSON:[/bold] {json_path}")
    console.print(f"[bold]Report:[/bold] {md_path}")
    if test_path:
        console.print(f"[bold]Generated pytest:[/bold] {test_path}")
    else:
        console.print("[dim]No test plan passed the auto-execution validator; findings remain in the report.[/dim]")


def _failure_threshold(report, threshold: str | None) -> bool:
    if not threshold:
        return False
    score = {Impact.LOW: 1, Impact.MEDIUM: 2, Impact.HIGH: 3, Impact.CRITICAL: 4}
    requested = score[Impact(threshold)]
    return any(score[item.impact] >= requested for item in report.scenarios)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(version=__version__, prog_name="whatif")
def main() -> None:
    """WhatIF: adversarial requirements and regression analysis."""


@main.command()
@click.argument("path", default=".", type=click.Path(path_type=Path, file_okay=False, exists=True))
@click.option("--config", "config_path", type=click.Path(path_type=Path, dir_okay=False))
@click.option("--provider", type=click.Choice(["ollama", "openai", "anthropic", "none"], case_sensitive=False))
@click.option("--model", type=str, help="Provider model identifier/tag.")
@click.option("--base", type=str, help="Git base ref. Defaults to CI base branch or HEAD~1.")
@click.option("--head", type=str, default=None, help="Git head ref. Defaults to HEAD.")
@click.option("--require-ai", is_flag=True, help="Fail instead of falling back when the AI provider is unavailable.")
@click.option("--allow-hosted", is_flag=True, help="Explicitly allow repository context to be sent to a hosted/remote AI endpoint.")
@click.option("--no-tests", is_flag=True, help="Do not generate validated pytest probes.")
@click.option("--fail-on", type=click.Choice(["low", "medium", "high", "critical"]), help="Exit 2 if a finding at or above this impact exists.")
@click.option("-v", "--verbose", is_flag=True)
def analyze(
    path: Path,
    config_path: Path | None,
    provider: str | None,
    model: str | None,
    base: str | None,
    head: str | None,
    require_ai: bool,
    allow_hosted: bool,
    no_tests: bool,
    fail_on: str | None,
    verbose: bool,
) -> None:
    """Analyze a repository change and its regression blast radius."""
    root = path.resolve()
    try:
        config = load_config(root, config_path)
        _apply_overrides(config, provider, model, base, head, require_ai, no_tests)
        validate_config(config)
        reasoning = create_provider(config.ai)
        _authorize_provider(reasoning, allow_hosted)
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    log_path = configure_logging(root, verbose)

    if reasoning.privacy == "hosted":
        console.print(
            f"[yellow]AI provider: {reasoning.name}. Selected repository context may be transmitted externally.[/yellow]"
        )
    elif reasoning.name == "none":
        console.print("[cyan]AI provider: none. Deterministic analysis only; no source context leaves the machine.[/cyan]")
    else:
        console.print(
            f"[green]AI provider: {reasoning.name}. Configured endpoint is treated as local/private: {config.ai.base_url}[/green]"
        )

    try:
        report = analyze_repository(root, config, reasoning)
    except Exception as exc:
        console.print(f"[red]Analysis failed:[/red] {exc}")
        if verbose:
            raise
        raise click.ClickException(str(exc)) from exc

    json_path = write_json_report(report, root)
    md_path = write_markdown_report(report, root)
    test_path = None
    if config.tests.generate:
        test_path = generate_pytest(report, root, config.tests.output_dir)
    _print_summary(report, json_path, md_path, test_path)
    console.print(f"[dim]Run log: {log_path}[/dim]")

    if _failure_threshold(report, fail_on):
        raise click.exceptions.Exit(2)


@main.command(name="scan")
@click.argument("path", default=".", type=click.Path(path_type=Path, file_okay=False, exists=True))
@click.option("--llm", "llm_mode", type=click.Choice(["on", "off"]), default=None, hidden=True)
@click.option("--timeout", type=float, default=None)
@click.option("--max-chars", type=int, default=None)
@click.option("--overlap", type=int, default=None, hidden=True)
@click.option("--provider", type=click.Choice(["ollama", "openai", "anthropic", "none"]), default=None)
@click.option("--model", type=str, default=None)
@click.option("--allow-hosted", is_flag=True)
def scan_alias(
    path: Path,
    llm_mode: str | None,
    timeout: float | None,
    max_chars: int | None,
    overlap: int | None,
    provider: str | None,
    model: str | None,
    allow_hosted: bool,
) -> None:
    """Compatibility alias for 0.1.x. Prefer `whatif analyze`."""
    root = path.resolve()
    config = load_config(root)
    if llm_mode == "off":
        config.ai.provider = "none"
    elif provider:
        config.ai.provider = provider
    if model:
        config.ai.model = model
    if timeout is not None:
        config.ai.timeout_seconds = timeout
    if max_chars is not None:
        config.analysis.max_context_chars = max_chars
    if overlap is not None:
        console.print("[yellow]--overlap is deprecated in V2 and is ignored.[/yellow]")
    validate_config(config)
    console.print("[yellow]`whatif scan` is retained for compatibility. Prefer `whatif analyze`.[/yellow]")
    reasoning = create_provider(config.ai)
    _authorize_provider(reasoning, allow_hosted)
    configure_logging(root)
    report = analyze_repository(root, config, reasoning)
    json_path = write_json_report(report, root)
    md_path = write_markdown_report(report, root)
    test_path = generate_pytest(report, root, config.tests.output_dir) if config.tests.generate else None
    _print_summary(report, json_path, md_path, test_path)


@main.command()
@click.argument("path", default=".whatif/tests", type=click.Path(path_type=Path))
@click.option("--pytest-arg", "pytest_args", multiple=True, help="Additional argument forwarded to pytest. Repeatable.")
def test(path: Path, pytest_args: tuple[str, ...]) -> None:
    """Explicitly execute generated pytest probes."""
    try:
        code = run_generated_tests(path, list(pytest_args))
    except (RuntimeError, FileNotFoundError) as exc:
        raise click.ClickException(str(exc)) from exc
    raise click.exceptions.Exit(code)


@main.command()
@click.option("--provider", type=click.Choice(["ollama", "openai", "anthropic", "none"]), default=None)
@click.option("--model", type=str, default=None)
@click.argument("path", default=".", type=click.Path(path_type=Path, file_okay=False, exists=True))
def doctor(provider: str | None, model: str | None, path: Path) -> None:
    """Check installation, Git, AI provider, and optional test dependencies."""
    root = path.resolve()
    config = load_config(root)
    if provider is not None:
        config.ai.provider = provider
    if model is not None:
        config.ai.model = model
    reasoning = create_provider(config.ai)
    ok, detail = reasoning.doctor()

    table = Table(title="WhatIF doctor")
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Detail")
    table.add_row("Python", "OK", sys.version.split()[0])
    table.add_row("Git", "OK" if shutil.which("git") else "WARN", shutil.which("git") or "not found; full-scan fallback will be used")
    table.add_row("AI provider", "OK" if ok else "WARN", detail)
    try:
        import pytest  # noqa: F401
        pytest_status = ("OK", "pytest installed")
    except ImportError:
        pytest_status = ("WARN", "install .[test] to run generated probes")
    table.add_row("pytest", *pytest_status)
    console.print(table)
    if not ok and config.ai.require_ai:
        raise click.exceptions.Exit(1)


@main.command()
@click.argument("path", default=".", type=click.Path(path_type=Path, file_okay=False, exists=True))
@click.option("--force", is_flag=True, help="Overwrite an existing whatif.toml.")
def init(path: Path, force: bool) -> None:
    """Create a starter whatif.toml configuration."""
    destination = path.resolve() / "whatif.toml"
    if destination.exists() and not force:
        raise click.ClickException(f"{destination} already exists. Use --force to overwrite it.")
    try:
        from importlib.resources import files

        template = files("whatif_core").joinpath("templates/whatif.toml").read_text(encoding="utf-8")
    except Exception:
        template = '[ai]\nprovider = "ollama"\nmodel = "qwen3"\n'
    destination.write_text(template, encoding="utf-8")
    console.print(f"Created {destination}")


@main.command()
@click.argument("hypothesis", type=str)
@click.option("--summary", type=click.Path(path_type=Path, dir_okay=False, exists=True), default=Path(".whatif/report.json"))
def scenario(hypothesis: str, summary: Path) -> None:
    """Search an existing V2 report for scenarios related to a hypothesis."""
    data = json.loads(summary.read_text(encoding="utf-8"))
    terms = {term.lower() for term in re_split_words(hypothesis) if len(term) > 2}
    matches = []
    for item in data.get("scenarios", []):
        haystack = " ".join(
            str(item.get(key, "")) for key in ("title", "what_if", "consequence", "affected_behavior")
        ).lower()
        score = sum(1 for term in terms if term in haystack)
        if score:
            matches.append((score, item))
    matches.sort(key=lambda pair: pair[0], reverse=True)
    if not matches:
        console.print("No related scenario found in the saved report.")
        return
    for _, item in matches[:10]:
        console.print(f"[bold]{item.get('id', '')}[/bold] {item.get('title', '')}")
        console.print(f"  What if: {item.get('what_if', '')}")
        console.print(f"  Consequence: {item.get('consequence', '')}")


def re_split_words(value: str) -> list[str]:
    import re

    return re.findall(r"[A-Za-z0-9_]+", value)


if __name__ == "__main__":
    main()
