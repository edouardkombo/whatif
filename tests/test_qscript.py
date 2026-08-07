from whatif_core.analysis.qscript import parse_qscript
from whatif_core.models import FileRecord


def _record(content: str) -> FileRecord:
    return FileRecord(
        path="ticket.qscript",
        language="qscript",
        size=len(content),
        is_qscript=True,
        content=content,
    )


def test_qscript_is_coverage_evidence_only():
    contracts = parse_qscript(
        [_record('''Test: Create User\nPOST "/users"\nAssert response.status is 201\nEnd\n''')]
    )
    assert len(contracts) == 1
    assert contracts[0].test_name == "Create User"
    assert contracts[0].actions == ["POST /users"]
    assert contracts[0].assertions == ["response.status is 201"]


def test_qscript_reader_accepts_curl_style_and_ui_actions():
    contracts = parse_qscript(
        [
            _record(
                '''Test: API and UI\nCURL POST "/users"\nGoto "/users/1"\nClick "#save"\nAssert response.status is 201\nEnd\n'''
            )
        ]
    )
    assert contracts[0].actions[0] == "POST /users"
    assert 'Goto "/users/1"' in contracts[0].actions
    assert 'Click "#save"' in contracts[0].actions


def test_qscript_reader_accepts_shell_curl_x_method():
    contracts = parse_qscript(
        [_record('''Test: Curl shell\ncurl -X POST "/users"\nAssert response.status is 201\nEnd\n''')]
    )
    assert contracts[0].actions[0] == "POST /users"
