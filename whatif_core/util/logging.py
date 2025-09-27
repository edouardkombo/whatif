from pathlib import Path
from datetime import datetime
import sys

class RunLogger:
    def __init__(self, root: str = ".whatif"):
        self.root = Path(root)
        self.logdir = self.root / "logs"
        self.errdir = self.root / "errors"
        self.logdir.mkdir(parents=True, exist_ok=True)
        self.errdir.mkdir(parents=True, exist_ok=True)
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        self.path = self.logdir / f"scan_{ts}.log"
        self._fh = self.path.open("a", encoding="utf-8")

    def line(self, msg: str, echo: bool = True):
        ts = datetime.utcnow().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"
        self._fh.write(line)
        self._fh.flush()
        if echo:
            sys.stderr.write(line)
            sys.stderr.flush()

    def write_error_file(self, relpath: str, content: str):
        # one error file per input file for quick debugging
        safe = relpath.replace("/", "_").replace("\\", "_")
        (self.errdir / f"{safe}.err.txt").write_text(content, encoding="utf-8")

    def close(self):
        try:
            self._fh.flush()
            self._fh.close()
        except Exception:
            pass

