from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path


def configure_logging(root: Path, verbose: bool = False) -> Path:
    log_dir = root / ".whatif" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    log_path = log_dir / f"analyze_{stamp}.log"

    logger = logging.getLogger("whatif")
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return log_path
