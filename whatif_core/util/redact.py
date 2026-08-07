from __future__ import annotations

import re

# Conservative redaction for context sent to an AI provider. This is a guardrail,
# not a replacement for a dedicated secret scanner.
_ASSIGNMENT_RE = re.compile(
    r"(?i)(\b[A-Z0-9_]*(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|secret|password|passwd)\b\s*[:=]\s*)([\"']?)([^\s,;\"']{4,})(\2)"
)
_BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._~+\-/=]{8,}")
_BASIC_RE = re.compile(r"(?i)(Basic\s+)[A-Za-z0-9+/=]{8,}")
_AUTH_ASSIGNMENT_RE = re.compile(
    r"(?i)(\bAuthorization\b\s*[:=]\s*)([^\r\n]+)"
)
_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.DOTALL,
)


def redact_secrets(text: str) -> str:
    text = _PRIVATE_KEY_RE.sub("<REDACTED_PRIVATE_KEY>", text)
    text = _BEARER_RE.sub(r"\1<REDACTED>", text)
    text = _BASIC_RE.sub(r"\1<REDACTED>", text)
    text = _AUTH_ASSIGNMENT_RE.sub(r"\1<REDACTED>", text)
    text = _ASSIGNMENT_RE.sub(r"\1\2<REDACTED>\4", text)
    return text
