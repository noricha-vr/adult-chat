from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


Role = Literal["system", "user", "assistant"]


class Message(BaseModel):
    role: Role
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class History(BaseModel):
    messages: List[Message] = Field(default_factory=list)


class AppConfig(BaseModel):
    model: str = Field(default="x-ai/grok-3-mini")
    api_key_env: str = Field(default="OPENROUTER_API_KEY")
    http_referer: Optional[str] = None
    x_title: Optional[str] = None
    prompt_path: str = Field(default="prompts/system.txt")
    history_path: str = Field(default="data/history.json")
    sessions_dir: str = Field(default="data/sessions")
    current_session_path: str = Field(default="data/current_session.txt")
    current_prompt_path: str = Field(default="data/current_prompt.txt")
    exports_dir: str = Field(default="data/exports")
    log_dir: str = Field(default="logs")
    dev_mode: bool = Field(default=True)
    mock: bool = Field(default=False)
    # API呼び出し制御
    request_timeout_sec: float = Field(default=60.0)
    max_retries: int = Field(default=3)
    retry_backoff_base_sec: float = Field(default=1.0)
    retry_backoff_factor: float = Field(default=2.0)
    retry_jitter_sec: float = Field(default=0.25)
