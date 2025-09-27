# whatif_core/llm/provider_loader.py
import importlib
from .adapter import _REGISTRY  # internal registry from adapter

_ALIAS = {
    "ollama": "whatif_core.llm.providers.ollama",
    "openai": "whatif_core.llm.providers.openai",
    "deepseek": "whatif_core.llm.providers.deepseek",
    "grok": "whatif_core.llm.providers.grok",
    "qwen_http": "whatif_core.llm.providers.qwen_http",
}

def ensure_provider_loaded(name: str) -> None:
    if name in _REGISTRY:
        return
    mod_path = _ALIAS.get(name)
    if not mod_path:
        # allow fully-qualified module path too
        mod_path = name
    importlib.import_module(mod_path)

