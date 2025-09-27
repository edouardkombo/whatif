from dataclasses import dataclass
from typing import Dict, Any, Optional, Protocol, Iterator

class LLMError(RuntimeError): ...
class LLMOutputInvalid(LLMError): ...

@dataclass(frozen=True)
class LLMParams:
    model: str
    temperature: float = 0.0
    top_p: float = 1.0
    max_tokens: int = 1024
    seed: Optional[int] = 42
    timeout_seconds: int = 30
    stream: bool = False

@dataclass(frozen=True)
class LLMRequest:
    prompt: str
    params: LLMParams
    metadata: Dict[str, Any]

@dataclass(frozen=True)
class LLMResponse:
    text: str
    tokens_in: int
    tokens_out: int
    model: str
    provider: str

class LLMProvider(Protocol):
    name: str
    def generate(self, req: LLMRequest) -> LLMResponse: ...
    def stream(self, req: LLMRequest) -> Iterator[str]: ...

_REGISTRY: Dict[str, LLMProvider] = {}

def register(provider: LLMProvider) -> None:
    _REGISTRY[provider.name] = provider

def get_provider(name: str) -> LLMProvider:
    if name not in _REGISTRY:
        raise LLMError(f"Unknown provider '{name}'. Available: {', '.join(sorted(_REGISTRY.keys()))}")
    return _REGISTRY[name]
