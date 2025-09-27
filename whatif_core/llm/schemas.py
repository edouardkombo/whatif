# whatif_core/llm/schemas.py
from pydantic import BaseModel, Field, ValidationError
from typing import List, Optional

class Proposition(BaseModel):
    pid: Optional[str] = None
    text: str
    subject: Optional[str] = None
    relation: Optional[str] = None
    object: Optional[str] = None
    negated: bool = False
    scope: str = "file"
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)

class PropsResponse(BaseModel):
    propositions: List[Proposition] = []

