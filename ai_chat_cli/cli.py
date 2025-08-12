from __future__ import annotations

import os
import sys
from typing import List

from .logger import get_logger
from .models import AppConfig, History, Message
from .openrouter import chat_completion
from .storage import (
    append_and_save,
    load_history,
    save_history,
    load_history_for_session,
    save_history_for_session,
)
from .sessions import (
    DEFAULT_SESSION,
    get_current_session,
    get_history_path_for,
    list_sessions,
    set_current_session,
    rename_session,
    remove_session,
)
from .prompts import (
    DEFAULT_PROMPT,
    get_current_prompt_name,
    list_prompts,
    prompt_path_from_name,
    set_current_prompt_name,
)


def load_env_local(path: str = "env.local") -> None:
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if "=" in s:
                k, v = s.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def load_system_prompt(path: str) -> str:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            text = f.read().strip()
            if text:
                return text
    # フォールバック（安全な一般プロンプト）
    return (
        "あなたはフレンドリーな会話アシスタントです。ユーザーの指示に丁寧に答え、"
        "必要に応じて質問を返して会話を継続します。"
    )


def ensure_dirs(config: AppConfig) -> None:
    os.makedirs(os.path.dirname(config.history_path), exist_ok=True)
    os.makedirs(config.log_dir, exist_ok=True)
    os.makedirs(os.path.dirname(config.prompt_path), exist_ok=True)
    os.makedirs(config.exports_dir, exist_ok=True)


def build_initial_messages(history: History, system_prompt: str) -> List[Message]:
    msgs: List[Message] = [Message(role="system", content=system_prompt)]
    msgs.extend(history.messages)
    return msgs


def print_user(content: str) -> None:
    sys.stdout.write(f"あなた> {content}\n")
    sys.stdout.flush()


def print_assistant(content: str) -> None:
    sys.stdout.write(f"あい> {content}\n")
    sys.stdout.flush()


def main() -> None:
    load_env_local()
    config = AppConfig()
    # 環境変数から上書き
    config.http_referer = os.environ.get("HTTP_REFERER") or config.http_referer
    config.x_title = os.environ.get("X_TITLE") or config.x_title
    config.model = os.environ.get("OPENROUTER_MODEL") or config.model
    dev_env = (os.environ.get("DEV_MODE") or "1").lower()
    config.dev_mode = dev_env in {"1", "true", "yes", "on"}
    mock_env = (os.environ.get("MOCK") or "0").lower()
    config.mock = mock_env in {"1", "true", "yes", "on"}
    # リトライ/タイムアウト系の環境変数
    def _to_int(s: str | None, default: int) -> int:
        try:
            return int(s) if s is not None else default
        except Exception:
            return default

    def _to_float(s: str | None, default: float) -> float:
        try:
            return float(s) if s is not None else default
        except Exception:
            return default

    config.request_timeout_sec = _to_float(os.environ.get("OPENROUTER_TIMEOUT_SEC"), config.request_timeout_sec)
    config.max_retries = _to_int(os.environ.get("OPENROUTER_MAX_RETRIES"), config.max_retries)
    config.retry_backoff_base_sec = _to_float(os.environ.get("OPENROUTER_BACKOFF_BASE"), config.retry_backoff_base_sec)
    config.retry_backoff_factor = _to_float(os.environ.get("OPENROUTER_BACKOFF_FACTOR"), config.retry_backoff_factor)
    config.retry_jitter_sec = _to_float(os.environ.get("OPENROUTER_BACKOFF_JITTER"), config.retry_jitter_sec)
    ensure_dirs(config)
    logger = get_logger("ai_chat_cli.cli", log_dir=config.log_dir, dev_mode=config.dev_mode)

    # 現在のセッション/プロンプトを決定
    current_session = get_current_session(config)
    current_prompt = get_current_prompt_name(config)
    history_path = get_history_path_for(config, current_session)
    history = load_history(history_path) if os.path.exists(history_path) else History(messages=[])
    system_prompt = load_system_prompt(prompt_path_from_name(config, current_prompt))

    logger.info("cli_start", extra={"extra": {"messages": len(history.messages)}})
    sys.stdout.write("/reset で履歴クリア, /exit で終了\n")
    sys.stdout.write(f"現在のセッション: {current_session} | プロンプト: {current_prompt}\n")
    sys.stdout.flush()

    while True:
        try:
            user_input = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            sys.stdout.write("\nさようなら！\n")
            sys.stdout.flush()
            break

        if not user_input:
            continue

        if user_input.lower() in {"/exit", ":q", ":wq"}:
            sys.stdout.write("終了します。\n")
            sys.stdout.flush()
            break

        # コマンド処理
        if user_input.startswith("/"):
            parts = user_input.split()
            cmd = parts[0].lower()

            if cmd == "/reset":
                history = History(messages=[])
                save_history_for_session(config, current_session, history)
                sys.stdout.write("履歴をクリアしました。\n")
                sys.stdout.flush()
                continue

            if cmd in {"/sessions", "/session"}:
                if len(parts) == 1 or parts[1] in {"list", "ls"}:
                    names = list_sessions(config)
                    line = ", ".join([f"*{n}" if n == current_session else n for n in names])
                    sys.stdout.write(f"セッション一覧: {line}\n")
                    sys.stdout.flush()
                    continue
                action = parts[1]
                if action == "export":
                    # /session export <name> [<path>]
                    if len(parts) >= 3:
                        target = parts[2]
                    else:
                        target = current_session
                    path = parts[3] if len(parts) >= 4 else os.path.join(config.exports_dir, f"{target}.json")
                    try:
                        h = load_history_for_session(config, target)
                        with open(path, "w", encoding="utf-8") as f:
                            import json

                            json.dump(h.model_dump(mode="json"), f, ensure_ascii=False, indent=2)
                        sys.stdout.write(f"セッション '{target}' を '{path}' にエクスポートしました。\n")
                    except Exception as e:  # noqa: BLE001
                        sys.stdout.write(f"エクスポート失敗: {e}\n")
                    sys.stdout.flush()
                    continue
                if action == "import" and len(parts) >= 4:
                    # /session import <name> <path>
                    name = parts[2]
                    path = parts[3]
                    try:
                        import json

                        with open(path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        if isinstance(data, list):
                            payload = {"messages": data}
                        elif isinstance(data, dict) and "messages" in data:
                            payload = data
                        else:
                            raise ValueError("JSON形式が不正です（messages配列が必要）")
                        hist = History(**payload)
                        save_history_for_session(config, name, hist)
                        sys.stdout.write(f"'{path}' をセッション '{name}' としてインポートしました。\n")
                    except Exception as e:  # noqa: BLE001
                        sys.stdout.write(f"インポート失敗: {e}\n")
                    sys.stdout.flush()
                    continue
                if action == "new" and len(parts) >= 3:
                    new_name = parts[2]
                    # 空の履歴を作成して切替
                    history = History(messages=[])
                    save_history_for_session(config, new_name, history)
                    set_current_session(config, new_name)
                    current_session = new_name
                    sys.stdout.write(f"新規セッション '{new_name}' を作成し、切り替えました。\n")
                    sys.stdout.flush()
                    continue
                if action == "use" and len(parts) >= 3:
                    use_name = parts[2]
                    set_current_session(config, use_name)
                    current_session = use_name
                    history = load_history_for_session(config, current_session)
                    sys.stdout.write(f"セッションを '{use_name}' に切り替えました。\n")
                    sys.stdout.flush()
                    continue
                if action == "rename" and len(parts) >= 4:
                    old, new = parts[2], parts[3]
                    try:
                        rename_session(config, old, new)
                        if current_session == old:
                            current_session = new
                        sys.stdout.write(f"セッション名を '{old}' から '{new}' に変更しました。\n")
                    except FileNotFoundError as e:
                        sys.stdout.write(str(e) + "\n")
                    except FileExistsError as e:
                        sys.stdout.write(str(e) + "\n")
                    sys.stdout.flush()
                    continue
                if action in {"rm", "del", "remove", "delete"} and len(parts) >= 3:
                    name = parts[2]
                    try:
                        remove_session(config, name)
                        if current_session == name:
                            current_session = DEFAULT_SESSION
                            history = load_history_for_session(config, current_session)
                        sys.stdout.write(f"セッション '{name}' を削除しました。\n")
                    except ValueError as e:
                        sys.stdout.write(str(e) + "\n")
                    sys.stdout.flush()
                    continue
                sys.stdout.write(
                    "使い方: /session list | /session new <name> | /session use <name> | /session rename <old> <new> | /session rm <name> | /session export [<name>] [<path>] | /session import <name> <path>\n"
                )
                sys.stdout.flush()
                continue

            if cmd in {"/prompts", "/prompt"}:
                if len(parts) == 1 or parts[1] in {"list", "ls"}:
                    names = list_prompts(config)
                    line = ", ".join([f"*{n}" if n == current_prompt else n for n in names])
                    sys.stdout.write(f"プロンプト一覧: {line}\n")
                    sys.stdout.flush()
                    continue
                action = parts[1]
                if action == "use" and len(parts) >= 3:
                    name = parts[2]
                    set_current_prompt_name(config, name)
                    current_prompt = name
                    system_prompt = load_system_prompt(prompt_path_from_name(config, current_prompt))
                    sys.stdout.write(f"プロンプトを '{name}' に切り替えました。\n")
                    sys.stdout.flush()
                    continue
                if action == "new" and len(parts) >= 3:
                    name = parts[2]
                    p = prompt_path_from_name(config, name)
                    if os.path.exists(p):
                        sys.stdout.write("既に存在します。別名を指定してください。\n")
                        sys.stdout.flush()
                        continue
                    with open(p, "w", encoding="utf-8") as f:
                        f.write("# 新規プロンプト\n# ここにプロンプト本文を記述してください。\n")
                    sys.stdout.write(f"プロンプト '{name}' を作成しました: {p}\n")
                    sys.stdout.flush()
                    continue
                if action == "copy" and len(parts) >= 4:
                    src, dst = parts[2], parts[3]
                    sp = prompt_path_from_name(config, src)
                    dp = prompt_path_from_name(config, dst)
                    if not os.path.exists(sp):
                        sys.stdout.write(f"元プロンプト '{src}' が見つかりません。\n")
                        sys.stdout.flush()
                        continue
                    if os.path.exists(dp):
                        sys.stdout.write("コピー先が既に存在します。別名を指定してください。\n")
                        sys.stdout.flush()
                        continue
                    with open(sp, "r", encoding="utf-8") as rf, open(dp, "w", encoding="utf-8") as wf:
                        wf.write(rf.read())
                    sys.stdout.write(f"'{src}' を '{dst}' にコピーしました。\n")
                    sys.stdout.flush()
                    continue
                if action in {"rm", "del", "remove", "delete"} and len(parts) >= 3:
                    name = parts[2]
                    if name == DEFAULT_PROMPT or name == "system":
                        sys.stdout.write("既定プロンプトは削除できません。\n")
                        sys.stdout.flush()
                        continue
                    p = prompt_path_from_name(config, name)
                    try:
                        if os.path.exists(p):
                            os.remove(p)
                        if current_prompt == name:
                            current_prompt = DEFAULT_PROMPT
                            set_current_prompt_name(config, current_prompt)
                            system_prompt = load_system_prompt(prompt_path_from_name(config, current_prompt))
                        sys.stdout.write(f"プロンプト '{name}' を削除しました。\n")
                    except Exception as e:  # noqa: BLE001
                        sys.stdout.write(f"削除失敗: {e}\n")
                    sys.stdout.flush()
                    continue
                if action == "show":
                    sys.stdout.write(f"現在のプロンプト: {current_prompt}\n")
                    sys.stdout.write("-----\n")
                    sys.stdout.write(system_prompt + "\n")
                    sys.stdout.write("-----\n")
                    sys.stdout.flush()
                    continue
                sys.stdout.write("使い方: /prompt list | /prompt use <name> | /prompt show | /prompt new <name> | /prompt copy <src> <dst> | /prompt rm <name>\n")
                sys.stdout.flush()
                continue

            if cmd in {"/help", "/?"}:
                sys.stdout.write(
                    "/reset, /exit, /sessions | /session (list|new <n>|use <n>|rename <o> <n>|rm <n>|export [<n>] [<path>]|import <n> <path>), /prompts | /prompt (list|use <n>|show|new <n>|copy <s> <d>|rm <n>)\n"
                )
                sys.stdout.flush()
                continue

        # Append user message
        user_msg = Message(role="user", content=user_input)
        history = append_and_save(get_history_path_for(config, current_session), history, user_msg)
        print_user(user_input)

        # Build messages with system
        msgs = build_initial_messages(history, system_prompt)
        reply = chat_completion(msgs, config)

        # Append assistant message
        assistant_msg = Message(role="assistant", content=reply)
        history = append_and_save(get_history_path_for(config, current_session), history, assistant_msg)
        print_assistant(reply)


if __name__ == "__main__":
    main()
