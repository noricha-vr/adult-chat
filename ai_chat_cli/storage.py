from __future__ import annotations

import json
import os
from typing import Tuple

from .models import AppConfig, History, Message
from .sessions import get_history_path_for


def ensure_paths(history_path: str) -> None:
    os.makedirs(os.path.dirname(history_path), exist_ok=True)
    if not os.path.exists(history_path):
        with open(history_path, "w", encoding="utf-8") as f:
            json.dump({"messages": []}, f, ensure_ascii=False, indent=2)


def load_history(history_path: str) -> History:
    ensure_paths(history_path)
    try:
        with open(history_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return History(**data)
    except Exception:
        # 破損している場合は初期化して復旧
        hist = History(messages=[])
        save_history(history_path, hist)
        return hist


def save_history(history_path: str, history: History) -> None:
    ensure_paths(history_path)
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history.model_dump(mode="json"), f, ensure_ascii=False, indent=2)


def append_and_save(history_path: str, history: History, *messages: Message) -> History:
    for m in messages:
        history.messages.append(m)
    save_history(history_path, history)
    return history


def load_history_for_session(config: AppConfig, session: str) -> History:
    path = get_history_path_for(config, session)
    ensure_paths(path)
    return load_history(path)


def save_history_for_session(config: AppConfig, session: str, history: History) -> None:
    path = get_history_path_for(config, session)
    save_history(path, history)
