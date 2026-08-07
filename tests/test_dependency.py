from whatif_core.analysis.dependency import build_blast_radius
from whatif_core.models import FileRecord


def test_python_reverse_dependency_builds_blast_radius():
    records = [
        FileRecord(path="app/user.py", language="python", size=1, imports=[], symbols=["User"]),
        FileRecord(path="app/auth.py", language="python", size=1, imports=["app.user"], symbols=[]),
        FileRecord(path="app/api.py", language="python", size=1, imports=["app.auth"], symbols=[]),
    ]
    blast = build_blast_radius(records, ["app/user.py"], depth=2)
    assert blast.changed_files == ["app/user.py"]
    assert blast.impacted_files == ["app/api.py", "app/auth.py"]
