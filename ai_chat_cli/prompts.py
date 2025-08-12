from __future__ import annotations

import glob
import os
from typing import List

from .models import AppConfig


DEFAULT_PROMPT = "system"


def ensure_prompt_paths(config: AppConfig) -> None:
    os.makedirs(os.path.dirname(config.current_prompt_path), exist_ok=True)
    os.makedirs(os.path.dirname(config.prompt_path), exist_ok=True)


def list_prompts(config: AppConfig) -> List[str]:
    ensure_prompt_paths(config)
    files = glob.glob(os.path.join(os.path.dirname(config.prompt_path), "*.txt"))
    names = [os.path.splitext(os.path.basename(f))[0] for f in files]
    if DEFAULT_PROMPT not in names:
        names.insert(0, DEFAULT_PROMPT)
    names = sorted(set(names))
    return names


def get_current_prompt_name(config: AppConfig) -> str:
    ensure_prompt_paths(config)
    if os.path.exists(config.current_prompt_path):
        try:
            with open(config.current_prompt_path, "r", encoding="utf-8") as f:
                name = f.read().strip() or DEFAULT_PROMPT
                return name
        except Exception:
            return DEFAULT_PROMPT
    return DEFAULT_PROMPT


def set_current_prompt_name(config: AppConfig, name: str) -> None:
    ensure_prompt_paths(config)
    with open(config.current_prompt_path, "w", encoding="utf-8") as f:
        f.write(name)


def prompt_path_from_name(config: AppConfig, name: str) -> str:
    return os.path.join(os.path.dirname(config.prompt_path), f"{name}.txt")

