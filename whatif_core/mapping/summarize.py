# whatif_core/mapping/summarize.py
from typing import List, Dict, Any
from datetime import datetime

def build_folder_summary(folder_path: str, file_maps: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Build a folder-level summary:
      - flattens per-file propositions, carrying 'provenance.file'
      - records every scanned file path (even if it yielded zero props)
      - keeps simple stats
    """
    propositions: list[dict] = []
    scanned_files: list[str] = []

    for m in file_maps:
        file_meta = m.get("file", {}) or {}
        fpath = file_meta.get("path", "")
        if fpath:
            scanned_files.append(fpath)
        for p in m.get("propositions", []) or []:
            propositions.append({**p, "provenance": {"file": fpath}})

    return {
        "schema": "logic_map.v1",
        "kind": "folder_summary",
        "folder": folder_path,
        "stats": {
            "files": len(file_maps),
            "propositions": len(propositions),
        },
        "generated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "propositions": propositions,
        "scanned_files": sorted(set(scanned_files)),
        "notes": []
    }

