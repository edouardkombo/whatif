from dataclasses import dataclass, field
from typing import List, Dict, Any

@dataclass
class Proposition:
    pid: str
    text: str
    canonical: Dict[str, Any]
    negated: bool
    scope: str
    confidence: float
    evidence: Dict[str, Any]

@dataclass
class LogicMap:
    file_path: str
    sha256: str
    propositions: List[Proposition] = field(default_factory=list)
    notes: List[Dict[str,Any]] = field(default_factory=list)
