# whatif_core/verdicts/whatif_engine.py
from typing import List, Dict, Any
import re

def _norm(s: str | None) -> str:
    return (s or "").strip().lower()

def _witness_from(props: List[Dict[str, Any]], *needles: str) -> str:
    """
    Pick a representative witness file path from propositions' provenance.
    Priority: any file path containing one of the given substrings; otherwise first available.
    """
    lowered_needles = tuple(n.lower() for n in needles if n)
    # prefer a file that matches any needle
    for p in props:
        prov = p.get("provenance") or {}
        filep = (prov.get("file") or p.get("file") or "")
        if not filep:
            continue
        if any(n in filep.lower() for n in lowered_needles):
            return filep
    # fallback: first with provenance
    for p in props:
        prov = p.get("provenance") or {}
        filep = prov.get("file") or p.get("file") or ""
        if filep:
            return filep
    return ""

def _contains_any(texts_lc: List[str], *terms: str) -> bool:
    terms_lc = [t.lower() for t in terms]
    return any(any(t in s for t in terms_lc) for s in texts_lc)

def _re_search_any(texts_lc: List[str], *patterns: str) -> bool:
    rs = [re.compile(p, re.I) for p in patterns]
    for s in texts_lc:
        for r in rs:
            if r.search(s):
                return True
    return False

def infer_consequences(
    propositions: List[Dict[str, Any]],
    files_index: List[str] | None = None
) -> List[Dict[str, Any]]:
    """
    Domain-aware consequence generator for ai_email_agent.
    Produces realistic what-ifs tied to observed propositions (text + subject/relation/object),
    with file-based fallbacks to surface likely risks even when extraction is sparse.
    """
    props = propositions
    texts: List[str] = [(p.get("text") or "").strip() for p in props]
    texts_lc: List[str] = [t.lower() for t in texts]

    # Combine file paths from propositions and the full scanned list
    files_from_props = [(p.get("provenance") or {}).get("file", "") or p.get("file", "") for p in props]
    files_all = files_from_props + (files_index or [])
    files_lc = [f.lower() for f in files_all if f]

    out: List[Dict[str, Any]] = []

    # ---------- Signals (text-based) ----------
    # uniqueness of composite id (external_id, thread_id)
    has_ext_thread_unique = _re_search_any(
        texts_lc,
        r"\bexternal_id\b.*\bthread(_?id)?\b.*\b(unique|distinct|no duplicates?)\b",
        r"\b(unique|distinct|no duplicates?)\b.*\bthread(_?id)?\b",
    )
    has_ext_thread_pair = _re_search_any(texts_lc, r"\bexternal_id\b.*\bthread(_?id)?\b")

    # handoff logic flags
    has_handoff_logic = _contains_any(texts_lc, "handoff")

    # price band / clamping
    has_clamp_or_band = _contains_any(texts_lc, "clamp", "between", "band", "priceband", "range")
    has_vertical_band  = _contains_any(texts_lc, "band_for_vertical", "vertical band", "vertical pricing")

    # restyling + lists
    has_restyling_lists = (
        _contains_any(texts_lc, "restyle", "restyler", "restyling")
        and _contains_any(texts_lc, "ask", "list", "items")
    )

    # schema requirements
    has_required_schema = _re_search_any(
        texts_lc,
        r"\b(must have|should contain|required)\b",
        r"\bclassification\b.*\babusive\b",
        r"\bnormalizedfacts\b.*\bfacts\b",
        r"\brequirementsdecision\b.*\brationale\b",
    )

    # ---------- File-based fallbacks (robust if props are sparse) ----------
    def _in_file(name: str) -> bool:
        name = name.lower()
        return any(f.endswith("/" + name) or f.endswith("\\" + name) or f.endswith(name) for f in files_lc)

    in_tools        = _in_file("tools.py")
    in_templates    = _in_file("templates.py")
    in_contracts    = _in_file("contracts.py")
    in_orchestrator = _in_file("orchestrator.py")
    in_agents       = _in_file("agents.py")

    # ---------- Consequences ----------
    # 1) uniqueness of (external_id, thread_id)
    if has_ext_thread_unique:
        out.append({
            "severity": "critical",
            "headline": "What if `(external_id, thread_id)` isn’t unique? → Then evidence rows collide; joins/caches/analytics merge distinct events and audit trails become unreliable.",
            "witness": [_witness_from(props, "tools.py")],
            "law_ref": "non_contradiction",
        })
    elif has_ext_thread_pair or in_tools:
        out.append({
            "severity": "critical",
            "headline": "What if `(external_id, thread_id)` admits duplicates? → Evidence can collide; downstream joins/caches merge distinct events and degrade auditability.",
            "witness": [_witness_from(props, "tools.py")],
            "law_ref": "non_contradiction",
        })

    # 2) handoff flag vs lane
    if has_handoff_logic or in_orchestrator or in_agents:
        out.append({
            "severity": "major",
            "headline": "What if HANDOFF flags are set while `lane != HANDOFF`? → Then requests are misrouted or processed twice, creating inconsistent user flows and duplicate work.",
            "witness": [_witness_from(props, "orchestrator.py", "agents.py")],
            "law_ref": "non_contradiction",
        })

    # 3) clamping and pricing bands
    if has_clamp_or_band or in_tools:
        out.append({
            "severity": "major",
            "headline": "What if an anchor price falls outside its band? → It will be clamped, masking upstream mispricing/model drift and biasing downstream metrics and decisions.",
            "witness": [_witness_from(props, "tools.py")],
            "law_ref": "excluded_middle",
        })

    # 4) vertical band quality
    if has_vertical_band or in_tools:
        out.append({
            "severity": "major",
            "headline": "What if vertical pricing bands are wrong or missing? → Legit prices get over/under-clamped; quotes skew and negotiations misfire across verticals.",
            "witness": [_witness_from(props, "tools.py")],
            "law_ref": "identity",
        })

    # 5) restyling drift / forbidden terms
    if has_restyling_lists or in_templates or in_agents:
        out.append({
            "severity": "major",
            "headline": "What if restyling alters list contents or introduces forbidden terms? → Requirements drift from source intent and brand/policy rules are violated.",
            "witness": [_witness_from(props, "templates.py", "agents.py")],
            "law_ref": "identity",
        })

    # 6) required schema fields
    if has_required_schema or in_contracts:
        out.append({
            "severity": "major",
            "headline": "What if required schema fields are missing at runtime (e.g., `Classification.abusive`, `NormalizedFacts.facts`, `RequirementsDecision.rationale`)? → Serialization/validation fails or defaults hide data loss.",
            "witness": [_witness_from(props, "contracts.py")],
            "law_ref": "identity",
        })

    # ---------- Deduplicate + sort ----------
    seen = set()
    uniq: List[Dict[str, Any]] = []
    for v in out:
        if v["headline"] in seen:
            continue
        seen.add(v["headline"])
        # ensure witness list exists even if empty
        v["witness"] = v.get("witness") or []
        uniq.append(v)

    sev_order = {"critical": 0, "major": 1, "minor": 2}
    uniq.sort(key=lambda v: (sev_order.get(v["severity"], 9), v["headline"]))
    return uniq

def infer_consequences_for_scenario(
    propositions: List[Dict[str, Any]],
    scenario: str,
    files_index: List[str] | None = None
) -> List[Dict[str, Any]]:
    """
    Scenario router:
      - route by keywords to high-signal consequences
      - if nothing matches, fall back to top inferences from propositions+files
    """
    s = scenario.strip().lower()
    outs: List[Dict[str, Any]] = []

    if any(k in s for k in ("duplicate", "not unique", "unique", "collision", "dedupe", "composite key")):
        outs.append({
            "severity": "critical",
            "headline": "What if `(external_id, thread_id)` isn’t unique? → Then evidence rows collide; joins/caches/analytics merge distinct events and audit trails become unreliable.",
            "witness": [],
            "law_ref": "non_contradiction",
        })

    if "handoff" in s:
        outs.append({
            "severity": "major",
            "headline": "What if HANDOFF flags are set while `lane != HANDOFF`? → Then requests are misrouted or processed twice, creating inconsistent user flows and duplicate work.",
            "witness": [],
            "law_ref": "non_contradiction",
        })

    if any(k in s for k in ("price", "band", "clamp", "range", "priceband")):
        outs.append({
            "severity": "major",
            "headline": "What if an anchor price falls outside its band? → It will be clamped, masking upstream mispricing/model drift and biasing downstream metrics and decisions.",
            "witness": [],
            "law_ref": "excluded_middle",
        })

    if any(k in s for k in ("missing", "required", "schema", "field", "rationale", "abusive", "facts")):
        outs.append({
            "severity": "major",
            "headline": "What if required schema fields are missing at runtime (e.g., `Classification.abusive`, `NormalizedFacts.facts`, `RequirementsDecision.rationale`)? → Serialization/validation fails or defaults hide data loss.",
            "witness": [],
            "law_ref": "identity",
        })

    if not outs:
        outs = infer_consequences(propositions, files_index)[:8]

    # de-dup headlines
    seen = set()
    uniq: List[Dict[str, Any]] = []
    for v in outs:
        if v["headline"] in seen:
            continue
        seen.add(v["headline"])
        v["witness"] = v.get("witness") or []
        uniq.append(v)
    return uniq

