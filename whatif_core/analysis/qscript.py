from __future__ import annotations

import re

from whatif_core.models import FileRecord, QScriptContract

_TEST_RE = re.compile(r"^\s*(?:Test|Scenario)\s*:\s*(.+?)\s*$", re.IGNORECASE)
_DIRECT_HTTP_RE = re.compile(
    r'^\s*(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+["\']?([^"\'\s]+)', re.IGNORECASE
)
_PREFIXED_HTTP_RE = re.compile(
    r'^\s*(?:CURL|HTTP|REQUEST)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+["\']?([^"\'\s]+)',
    re.IGNORECASE,
)
_CURL_METHOD_RE = re.compile(r"(?:^|\s)-X\s*(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", re.IGNORECASE)
_CURL_TARGET_RE = re.compile(r"[\"'](https?://[^\"']+|/[^\"']+)[\"']")
_ASSERT_RE = re.compile(r"^\s*Assert\s+(.+)$", re.IGNORECASE)
_KNOWN_ACTION_RE = re.compile(
    r"^\s*(Goto|Click|Fill|FillAuto|ScrollTo|WaitFor|SaveSession|RestoreSession|AssertCookie|Viewport|WaitForPopup|SwitchToPopup|ClosePopup|SwitchToIFrame|ReturnFromIFrame)\b(.*)$",
    re.IGNORECASE,
)
_END_RE = re.compile(r"^\s*End\s*$", re.IGNORECASE)


def _normalize_http(method: str | None, target: str) -> str:
    method = (method or "GET").upper()
    target = target.strip().strip('"\'')
    return f"{method} {target}"


def parse_qscript(records: list[FileRecord]) -> list[QScriptContract]:
    """Read QScript as coverage evidence without importing or executing QScript itself.

    The reader intentionally accepts several API spellings (direct verbs, `CURL POST`,
    `HTTP POST`, and shell-like `curl`) so WhatIF is not tightly coupled to one adapter.
    Unknown lines are ignored rather than interpreted as executable instructions.
    """
    contracts: list[QScriptContract] = []
    for record in records:
        if not record.is_qscript:
            continue
        current: QScriptContract | None = None
        for raw_line in record.content.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            test_match = _TEST_RE.match(raw_line)
            if test_match:
                if current:
                    contracts.append(current)
                current = QScriptContract(file=record.path, test_name=test_match.group(1).strip())
                continue
            if current is None:
                continue
            if _END_RE.match(raw_line):
                contracts.append(current)
                current = None
                continue
            assert_match = _ASSERT_RE.match(raw_line)
            if assert_match:
                current.assertions.append(assert_match.group(1).strip())
                continue
            http_match = _DIRECT_HTTP_RE.match(raw_line) or _PREFIXED_HTTP_RE.match(raw_line)
            if http_match:
                current.actions.append(_normalize_http(http_match.group(1), http_match.group(2)))
                continue
            if line.lower().startswith("curl "):
                method_match = _CURL_METHOD_RE.search(raw_line)
                target_match = _CURL_TARGET_RE.search(raw_line)
                if target_match:
                    method = method_match.group(1) if method_match else "GET"
                    current.actions.append(_normalize_http(method, target_match.group(1)))
                    continue
            action_match = _KNOWN_ACTION_RE.match(raw_line)
            if action_match:
                command = action_match.group(1)
                rest = action_match.group(2).strip()
                current.actions.append(f"{command} {rest}".strip())
        if current:
            contracts.append(current)
    return contracts
