# whatif_core/llm/client.py
import json
from .adapter import LLMParams, LLMRequest, get_provider
from .provider_loader import ensure_provider_loaded
from ..util.jsonfix import extract_first_json, coerce_props_object, extract_between_sentinels

def generate_json(provider_name: str, model: str, prompt: str, params_overrides: dict, metadata: dict, *, soft_fail: bool = True) -> dict:
    params = LLMParams(model=model, **params_overrides)
    req = LLMRequest(prompt=prompt, params=params, metadata=metadata)
    ensure_provider_loaded(provider_name)
    provider = get_provider(provider_name)
    resp = provider.generate(req)

    txt = (resp.text or "").strip()

    # 1) Strict
    try:
        obj = json.loads(txt)
        return coerce_props_object(obj)
    except Exception:
        pass

    # 2) Sentinels
    block = extract_between_sentinels(txt)
    if block:
        try:
            obj = json.loads(block)
            return coerce_props_object(obj)
        except Exception:
            pass

    # 3) Generic repair
    try:
        obj = extract_first_json(txt)
        return coerce_props_object(obj)
    except Exception:
        # 4) Soft-fail
        if soft_fail:
            return {"propositions": []}
        # If you ever want to hard-fail, re-raise here:
        # raise
        return {"propositions": []}

