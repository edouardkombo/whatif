# whatif_core/util/jsonfix.py
import json
from typing import Any, Tuple, Optional

def try_load_json(s: str) -> Tuple[bool, Any]:
    try:
        return True, json.loads(s)
    except Exception:
        return False, None

def _strip_fence(block: str) -> str:
    # Remove ```json ... ``` or ``` ... ``` fences if present
    s = block.strip()
    if s.startswith("```"):
        # remove first line fence
        first_nl = s.find("\n")
        if first_nl != -1:
            s = s[first_nl + 1 :]
        # remove trailing fence
        if s.endswith("```"):
            s = s[:-3]
    return s.strip()

def _find_balanced_json(text: str, open_ch: str, close_ch: str, start_idx: int) -> Optional[str]:
    """
    Given text[start_idx] == open_ch, return the smallest balanced substring,
    or None if not found.
    """
    stack = 0
    i = start_idx
    in_str = False
    esc = False
    while i < len(text):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == "\"":
                in_str = False
        else:
            if ch == "\"":
                in_str = True
            elif ch == open_ch:
                stack += 1
            elif ch == close_ch:
                stack -= 1
                if stack == 0:
                    return text[start_idx : i + 1]
        i += 1
    return None

def _iter_json_candidates(text: str):
    """
    Yield candidate JSON substrings from:
    1) fenced blocks ```json ... ``` or ``` ... ```
    2) first balanced {...} or [...]
    """
    s = text

    # 1) fenced blocks: look for ``` and closing ```
    i = 0
    while True:
        start = s.find("```", i)
        if start == -1:
            break
        end = s.find("```", start + 3)
        if end == -1:
            break
        block = s[start : end + 3]
        yield _strip_fence(block)
        i = end + 3

    # 2) balanced objects and arrays
    for idx, ch in enumerate(s):
        if ch == "{":
            cand = _find_balanced_json(s, "{", "}", idx)
            if cand:
                yield cand
                break  # first balanced object is enough
        elif ch == "[":
            cand = _find_balanced_json(s, "[", "]", idx)
            if cand:
                yield cand
                break  # first balanced array is enough

def extract_between_sentinels(text: str, start="BEGIN_JSON", end="END_JSON"):
    s = text.find(start)
    if s == -1:
        return None
    e = text.find(end, s + len(start))
    if e == -1:
        return None
    return text[s + len(start):e].strip()


def extract_first_json(text: str) -> Any:
    # Fast path: whole response is JSON
    ok, obj = try_load_json(text)
    if ok:
        return obj

    # Candidates
    for cand in _iter_json_candidates(text):
        ok, obj = try_load_json(cand)
        if ok:
            return obj

    raise ValueError("No valid JSON found in text")

def coerce_props_object(obj: Any) -> dict:
    """
    Ensure a mapping with {"propositions": [...]}

    - If obj is a list: wrap as {"propositions": obj}
    - If obj is a dict and has 'propositions' list: keep it
    - If obj is a dict with 'data.propositions': unwrap
    - If obj looks like a single proposition: wrap it
    - Else: return empty
    """
    if isinstance(obj, list):
        return {"propositions": obj}
    if isinstance(obj, dict):
        if "propositions" in obj and isinstance(obj["propositions"], list):
            return {"propositions": obj["propositions"]}
        data = obj.get("data")
        if isinstance(data, dict) and isinstance(data.get("propositions"), list):
            return {"propositions": data["propositions"]}
        keys = set(obj.keys())
        if {"text"}.issubset(keys):  # minimal single-prop heuristic
            return {"propositions": [obj]}
    return {"propositions": []}

