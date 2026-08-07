from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class ScenarioType(StrEnum):
    FORGOTTEN_ACCEPTANCE = "forgotten_acceptance_criterion"
    REGRESSION = "regression"
    ARCHITECTURAL_REGRESSION = "architectural_regression"
    SECURITY = "security"
    RESILIENCE = "resilience"
    DATA_INTEGRITY = "data_integrity"
    COMPATIBILITY = "compatibility"
    OBSERVABILITY = "observability"


class Impact(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Testability(StrEnum):
    AUTO = "auto"
    SEMI_AUTO = "semi_auto"
    MANUAL = "manual"
    ARCHITECTURAL = "architectural"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class TestStrategy(StrEnum):
    HTTP = "http"
    BROWSER = "browser"
    PYTHON = "python"
    CLI = "cli"
    NONE = "none"


class Evidence(BaseModel):
    file: str
    line_start: int | None = None
    line_end: int | None = None
    excerpt: str = ""
    relation: str = ""


class TestAssertion(BaseModel):
    kind: str
    target: str = ""
    expected: Any = None


class TestAction(BaseModel):
    action: str
    target: str = ""
    value: str = ""


class TestPlan(BaseModel):
    strategy: TestStrategy
    title: str
    method: str | None = None
    path: str | None = None
    json_body: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    expected_status: int | None = None
    expected_json: dict[str, Any] = Field(default_factory=dict)
    actions: list[TestAction] = Field(default_factory=list)
    assertions: list[TestAssertion] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @field_validator("method")
    @classmethod
    def normalize_method(cls, value: str | None) -> str | None:
        return value.upper() if value else value


class Scenario(BaseModel):
    id: str = ""
    type: ScenarioType
    title: str
    what_if: str
    consequence: str
    affected_behavior: str = ""
    impact: Impact = Impact.MEDIUM
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    evidence: list[Evidence] = Field(default_factory=list)
    why_not_covered: str = ""
    suggested_action: str = ""
    testability: Testability = Testability.INSUFFICIENT_EVIDENCE
    test_plan: TestPlan | None = None
    source: str = "deterministic"

    @model_validator(mode="after")
    def require_evidence_for_high_confidence(self) -> "Scenario":
        if self.confidence >= 0.7 and not self.evidence:
            self.confidence = 0.55
        return self


class QScriptContract(BaseModel):
    file: str
    test_name: str
    actions: list[str] = Field(default_factory=list)
    assertions: list[str] = Field(default_factory=list)


class FileRecord(BaseModel):
    path: str
    language: str
    size: int
    content: str = ""
    is_changed: bool = False
    is_test: bool = False
    is_qscript: bool = False
    imports: list[str] = Field(default_factory=list)
    symbols: list[str] = Field(default_factory=list)


class ChangeSet(BaseModel):
    base_ref: str | None = None
    head_ref: str = "HEAD"
    changed_files: list[str] = Field(default_factory=list)
    diff_text: str = ""
    source: str = "fallback"


class BlastRadius(BaseModel):
    changed_files: list[str] = Field(default_factory=list)
    impacted_files: list[str] = Field(default_factory=list)
    relations: dict[str, list[str]] = Field(default_factory=dict)


class AnalysisStats(BaseModel):
    files_scanned: int = 0
    changed_files: int = 0
    impacted_files: int = 0
    qscript_contracts: int = 0
    existing_tests: int = 0
    scenarios: int = 0
    executable_tests: int = 0


class AnalysisReport(BaseModel):
    schema_version: str = "whatif.report.v2"
    generated_at: str = Field(
        default_factory=lambda: datetime.now(UTC).replace(microsecond=0).isoformat()
    )
    root: str
    provider: str
    model: str = ""
    privacy: str = "local"
    changes: ChangeSet
    blast_radius: BlastRadius
    qscript_contracts: list[QScriptContract] = Field(default_factory=list)
    scenarios: list[Scenario] = Field(default_factory=list)
    stats: AnalysisStats = Field(default_factory=AnalysisStats)
    notes: list[str] = Field(default_factory=list)

    def output_path(self, root: Path) -> Path:
        return root / ".whatif" / "report.json"
