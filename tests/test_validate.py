from whatif_core.analysis.validate import validate_scenarios
from whatif_core.models import (
    Evidence,
    FileRecord,
    Scenario,
    ScenarioType,
    TestPlan as WTestPlan,
    TestStrategy as WTestStrategy,
    Testability as WTestability,
)


def _scenario(path="/users"):
    return Scenario(
        type=ScenarioType.REGRESSION,
        title="User endpoint regression",
        what_if="What if it regresses?",
        consequence="Existing behaviour breaks.",
        evidence=[Evidence(file="api.py", line_start=1)],
        testability=WTestability.AUTO,
        source="ai:fake",
        test_plan=WTestPlan(
            strategy=WTestStrategy.HTTP,
            title="probe users",
            method="GET",
            path=path,
            expected_status=200,
        ),
    )


def test_auto_http_plan_requires_observed_path():
    records = [
        FileRecord(
            path="api.py",
            language="python",
            size=10,
            content='@app.get("/users", status_code=200)\ndef users(): pass',
        )
    ]
    result = validate_scenarios([_scenario()], records, [], allow_browser=True)
    assert result[0].testability == WTestability.AUTO


def test_unobserved_path_is_downgraded():
    records = [FileRecord(path="api.py", language="python", size=1, content='x = "/users"')]
    result = validate_scenarios([_scenario("/admin/delete-all")], records, [], allow_browser=True)
    assert result[0].testability == WTestability.SEMI_AUTO


def test_unknown_evidence_never_stays_auto():
    scenario = _scenario()
    scenario.evidence = [Evidence(file="invented.py")]
    result = validate_scenarios([scenario], [], [], allow_browser=True)
    assert result[0].testability == WTestability.INSUFFICIENT_EVIDENCE
    assert result[0].test_plan is None


def test_ai_invented_excerpt_downgrades_auto_plan():
    scenario = _scenario()
    scenario.source = "ai:fake"
    scenario.evidence = [
        Evidence(file="api.py", excerpt="this text was completely invented by the model and is nowhere in source")
    ]
    records = [
        FileRecord(
            path="api.py",
            language="python",
            size=10,
            content='@app.get("/users", status_code=200)\ndef users(): return []',
        )
    ]
    result = validate_scenarios([scenario], records, [], allow_browser=True)
    assert result[0].testability == WTestability.SEMI_AUTO
    assert result[0].confidence <= 0.65


def test_literal_authorization_header_is_not_auto_executable():
    scenario = _scenario()
    scenario.test_plan.headers = {"Authorization": "Bearer hard-coded-secret"}
    records = [
        FileRecord(
            path="api.py",
            language="python",
            size=10,
            content='@app.get("/users", status_code=200)\ndef users(): return []',
        )
    ]
    result = validate_scenarios([scenario], records, [], allow_browser=True)
    assert result[0].testability == WTestability.SEMI_AUTO


def test_browser_goto_cannot_use_non_relative_url():
    from whatif_core.models import TestAction, TestAssertion

    scenario = Scenario(
        type=ScenarioType.REGRESSION,
        title="Unsafe browser navigation",
        what_if="What if navigation escapes the target app?",
        consequence="Probe could execute unintended navigation.",
        evidence=[Evidence(file="ui.py", line_start=1)],
        testability=WTestability.AUTO,
        source="ai:fake",
        test_plan=WTestPlan(
            strategy=WTestStrategy.BROWSER,
            title="unsafe goto",
            path="/users",
            actions=[TestAction(action="goto", value="javascript:alert(1)")],
            assertions=[TestAssertion(kind="url_contains", expected="/users")],
        ),
    )
    records = [
        FileRecord(
            path="ui.py",
            language="python",
            size=100,
            content='ROUTE = "/users"\nSELECTOR = "#account"\nEXPECTED = "/users"',
        )
    ]
    result = validate_scenarios([scenario], records, [], allow_browser=True)
    assert result[0].testability == WTestability.SEMI_AUTO
