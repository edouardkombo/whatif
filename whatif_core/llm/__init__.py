# whatif_core/llm/__init__.py
try:
    from .providers import ollama  # noqa: F401
except Exception:
    pass
try:
    from .providers import openai  # noqa: F401
except Exception:
    pass

