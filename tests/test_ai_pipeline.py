import json
from pathlib import Path
from typing import Any

from whatif_core.analysis.ai import generate_ai_scenarios
from whatif_core.analysis.validate import validate_scenarios
from whatif_core.llm.base import ReasoningProvider
from whatif_core.models import FileRecord, Testability as WTestability


class FakeProvider(ReasoningProvider):
    name = "fake"
    privacy = "local"

    def __init__(self):
        super().__init__(model="fake")

    def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        return json.dumps(
            {
                "scenarios": [
                    {
                        "type": "regression",
                        "title": "Existing users endpoint should keep its status contract",
                        "what_if": "What if the change alters the existing users response status?",
                        "consequence": "A caller relying on 200 could break.",
                        "impact": "high",
                        "confidence": 0.9,
                        "evidence": [
                            {
                                "file": "api.py",
                                "line_start": 1,
                                "excerpt": '@app.get("/users", status_code=200)',
                                "relation": "existing route contract"
                            }
                        ],
                        "testability": "auto",
                        "test_plan": {
                            "strategy": "http",
                            "title": "preserve users status",
                            "method": "GET",
                            "path": "/users",
                            "expected_status": 200
                        }
                    }
                ]
            }
        )


def test_ai_auto_plan_survives_only_with_grounded_authority(tmp_path: Path):
    scenarios, notes = generate_ai_scenarios(FakeProvider(), "context", 5, retries=0)
    assert not notes
    records = [
        FileRecord(
            path="api.py",
            language="python",
            size=10,
            content='@app.get("/users", status_code=200)\ndef users(): return []',
        )
    ]
    validated = validate_scenarios(scenarios, records, [], allow_browser=True)
    assert validated[0].testability == WTestability.AUTO
