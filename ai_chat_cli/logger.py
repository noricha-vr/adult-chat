from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:  # type: ignore[override]
        payload: Dict[str, Any] = {
            "level": record.levelname,
            "time": datetime.utcnow().isoformat() + "Z",
            "message": record.getMessage(),
            "logger": record.name,
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        if hasattr(record, "extra") and isinstance(record.extra, dict):
            payload.update(record.extra)
        return json.dumps(payload, ensure_ascii=False)


def get_logger(name: str, log_dir: str, dev_mode: bool = True) -> logging.Logger:
    os.makedirs(log_dir, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG if dev_mode else logging.INFO)

    # Avoid duplicate handlers when re-init
    if logger.handlers:
        return logger

    file_handler = logging.FileHandler(os.path.join(log_dir, "dev.txt"))
    file_handler.setLevel(logging.DEBUG if dev_mode else logging.INFO)
    file_handler.setFormatter(JsonFormatter())
    logger.addHandler(file_handler)

    # Console handler minimal for UX
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING if dev_mode else logging.ERROR)
    console.setFormatter(JsonFormatter())
    logger.addHandler(console)

    logger.propagate = False
    return logger

