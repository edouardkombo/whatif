import hashlib, json

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def sha256_text(s: str) -> str:
    return sha256_bytes(s.encode("utf-8"))

def lmh_from_payload(payload: dict) -> str:
    canon = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return "LMH:" + sha256_text(canon)[:16]

