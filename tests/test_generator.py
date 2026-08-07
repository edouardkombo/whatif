from pathlib import Path

from whatif_core.models import (
    AnalysisReport,
    BlastRadius,
    ChangeSet,
    Evidence,
    Scenario,
    ScenarioType,
    TestPlan as WTestPlan,
    TestStrategy as WTestStrategy,
    Testability as WTestability,
)
from whatif_core.testing.generator import generate_pytest


def test_generated_http_probe_has_mutation_guard(tmp_path: Path):
    scenario = Scenario(
        id="WHATIF-001",
        type=ScenarioType.REGRESSION,
        title="Duplicate creation",
        what_if="What if it retries?",
        consequence="Duplicate state.",
        evidence=[Evidence(file="api.py")],
        testability=WTestability.AUTO,
        test_plan=WTestPlan(
            strategy=WTestStrategy.HTTP,
            title="retry create",
            method="POST",
            path="/users",
            json_body={"email": "a@example.com"},
            expected_status=201,
        ),
    )
    report = AnalysisReport(
        root=str(tmp_path),
        provider="none",
        changes=ChangeSet(),
        blast_radius=BlastRadius(),
        scenarios=[scenario],
    )
    path = generate_pytest(report, tmp_path, ".whatif/tests")
    assert path is not None
    text = path.read_text()
    assert "WHATIF_ALLOW_MUTATIONS" in text
    assert 'client.request(\'POST\', \'/users\'' in text


def test_no_executable_findings_remove_stale_generated_tests(tmp_path: Path):
    target = tmp_path / ".whatif" / "tests"
    target.mkdir(parents=True)
    stale = target / "test_whatif_generated.py"
    manifest = target / "generated_manifest.json"
    stale.write_text("raise RuntimeError('stale')\n")
    manifest.write_text("{}\n")
    report = AnalysisReport(
        root=str(tmp_path),
        provider="none",
        changes=ChangeSet(),
        blast_radius=BlastRadius(),
        scenarios=[],
    )
    path = generate_pytest(report, tmp_path, ".whatif/tests")
    assert path is None
    assert not stale.exists()
    assert not manifest.exists()


def test_generated_file_escapes_ai_controlled_title(tmp_path: Path):
    scenario = Scenario(
        id="WHATIF-666",
        type=ScenarioType.REGRESSION,
        title='triple """ quote\nraise RuntimeError("injected")',
        what_if="What if?",
        consequence="Something breaks.",
        evidence=[Evidence(file="api.py")],
        testability=WTestability.AUTO,
        test_plan=WTestPlan(
            strategy=WTestStrategy.HTTP,
            title="safe name",
            method="GET",
            path="/users",
            expected_status=200,
        ),
    )
    report = AnalysisReport(
        root=str(tmp_path),
        provider="none",
        changes=ChangeSet(),
        blast_radius=BlastRadius(),
        scenarios=[scenario],
    )
    path = generate_pytest(report, tmp_path, ".whatif/tests")
    assert path is not None
    compile(path.read_text(), str(path), "exec")


def test_generated_probe_validates_base_url_and_relative_paths(tmp_path: Path):
    scenario = Scenario(
        id="WHATIF-URL",
        type=ScenarioType.REGRESSION,
        title="Safe URL boundary",
        what_if="What if target URL is unsafe?",
        consequence="Probe could leave the test target.",
        evidence=[Evidence(file="api.py")],
        testability=WTestability.AUTO,
        test_plan=WTestPlan(
            strategy=WTestStrategy.HTTP,
            title="url boundary",
            method="GET",
            path="/users",
            expected_status=200,
        ),
    )
    report = AnalysisReport(
        root=str(tmp_path),
        provider="none",
        changes=ChangeSet(),
        blast_radius=BlastRadius(),
        scenarios=[scenario],
    )
    path = generate_pytest(report, tmp_path, ".whatif/tests")
    assert path is not None
    text = path.read_text()
    assert "def _validated_base_url" in text
    assert 'parsed.scheme not in {"http", "https"}' in text
    assert "path.startswith(\"//\")" in text
    compile(text, str(path), "exec")
