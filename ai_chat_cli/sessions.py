from __future__ import annotations

import os
from typing import List

from .models import AppConfig


DEFAULT_SESSION = "default"


def ensure_session_dir(config: AppConfig) -> None:
    os.makedirs(config.sessions_dir, exist_ok=True)
    os.makedirs(os.path.dirname(config.current_session_path), exist_ok=True)


def get_history_path_for(config: AppConfig, name: str) -> str:
    return os.path.join(config.sessions_dir, f"{name}.json")


def list_sessions(config: AppConfig) -> List[str]:
    ensure_session_dir(config)
    names: List[str] = []
    for fn in os.listdir(config.sessions_dir):
        if fn.endswith(".json"):
            names.append(os.path.splitext(fn)[0])
    names.sort()
    if DEFAULT_SESSION not in names:
        names.insert(0, DEFAULT_SESSION)
    return names


def get_current_session(config: AppConfig) -> str:
    ensure_session_dir(config)
    if os.path.exists(config.current_session_path):
        try:
            with open(config.current_session_path, "r", encoding="utf-8") as f:
                name = f.read().strip() or DEFAULT_SESSION
                return name
        except Exception:
            return DEFAULT_SESSION
    return DEFAULT_SESSION


def set_current_session(config: AppConfig, name: str) -> None:
    ensure_session_dir(config)
    with open(config.current_session_path, "w", encoding="utf-8") as f:
        f.write(name)


def session_file_path(config: AppConfig, name: str) -> str:
    return get_history_path_for(config, name)


def rename_session(config: AppConfig, old: str, new: str) -> None:
    ensure_session_dir(config)
    src = session_file_path(config, old)
    dst = session_file_path(config, new)
    if not os.path.exists(src):
        raise FileNotFoundError(f"セッション '{old}' は存在しません")
    if os.path.exists(dst):
        raise FileExistsError(f"セッション '{new}' は既に存在します")
    os.rename(src, dst)
    # 現在セッションならポインタも更新
    if get_current_session(config) == old:
        set_current_session(config, new)


def remove_session(config: AppConfig, name: str) -> None:
    ensure_session_dir(config)
    if name == DEFAULT_SESSION:
        raise ValueError("default セッションは削除できません")
    path = session_file_path(config, name)
    if os.path.exists(path):
        os.remove(path)
    # 現在セッションを削除した場合は default に戻す
    if get_current_session(config) == name:
        set_current_session(config, DEFAULT_SESSION)
