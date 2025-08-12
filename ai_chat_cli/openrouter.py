from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.request
from typing import Dict, List

from .logger import get_logger
from .models import AppConfig, Message


logger = get_logger("ai_chat_cli.openrouter", log_dir="logs", dev_mode=True)


def _get_api_key(config: AppConfig) -> str | None:
    return os.environ.get(config.api_key_env)


def _retryable_status(code: int) -> bool:
    return code in (408, 409, 429, 500, 502, 503, 504)


def chat_completion(messages: List[Message], config: AppConfig) -> str:
    if config.mock or not _get_api_key(config):
        return "[MOCK] これはモック応答です。接続設定を確認してください。"

    url = "https://openrouter.ai/api/v1/chat/completions"
    payload: Dict = {
        "model": config.model,
        "messages": [{"role": m.role, "content": m.content} for m in messages],
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {_get_api_key(config)}",
    }
    if config.http_referer:
        headers["HTTP-Referer"] = config.http_referer
    if config.x_title:
        headers["X-Title"] = config.x_title

    data = json.dumps(payload).encode("utf-8")

    attempt = 0
    last_error = None
    while attempt <= config.max_retries:
        attempt += 1
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        start = time.time()
        try:
            with urllib.request.urlopen(req, timeout=config.request_timeout_sec) as res:  # nosec: bandit[B310]
                body = res.read().decode("utf-8")
                elapsed = time.time() - start
                logger.info(
                    "openrouter_response",
                    extra={
                        "extra": {
                            "status": res.status,
                            "elapsed_sec": round(elapsed, 3),
                            "bytes": len(body),
                            "attempt": attempt,
                        }
                    },
                )
                data = json.loads(body)
                content = data["choices"][0]["message"]["content"]
                return content
        except urllib.error.HTTPError as e:
            status = getattr(e, "code", None)
            body = e.read().decode("utf-8", errors="ignore") if hasattr(e, "read") else ""
            logger.error(
                "openrouter_http_error",
                extra={
                    "extra": {
                        "status": status,
                        "reason": getattr(e, "reason", None),
                        "body": body[:500],
                        "attempt": attempt,
                    }
                },
            )
            # 非リトライ系のコードは即終了
            if status is not None and not _retryable_status(status):
                return f"[エラー] OpenRouter HTTPエラー: {status} {getattr(e, 'reason', '')}"

            # 429ならRetry-Afterヘッダを尊重
            sleep_sec = _compute_backoff(attempt, config)
            try:
                ra = e.headers.get("Retry-After") if hasattr(e, "headers") else None
                if ra is not None:
                    v = float(ra)
                    if v > 0:
                        sleep_sec = v
            except Exception:
                pass
            last_error = f"HTTP {status}"
            _sleep_with_log(sleep_sec, attempt)
        except Exception as e:  # noqa: BLE001
            logger.exception("openrouter_exception", extra={"extra": {"attempt": attempt, "error": str(e)}})
            last_error = str(e)
            if attempt > config.max_retries:
                break
            sleep_sec = _compute_backoff(attempt, config)
            _sleep_with_log(sleep_sec, attempt)

    return f"[エラー] OpenRouter リトライ上限に到達: {last_error}"


def _compute_backoff(attempt: int, config: AppConfig) -> float:
    base = config.retry_backoff_base_sec * (config.retry_backoff_factor ** max(0, attempt - 1))
    jitter = random.uniform(0, config.retry_jitter_sec)
    return base + jitter


def _sleep_with_log(seconds: float, attempt: int) -> None:
    seconds = max(0.0, float(seconds))
    logger.info("retry_sleep", extra={"extra": {"attempt": attempt, "sleep_sec": round(seconds, 3)}})
    time.sleep(seconds)
