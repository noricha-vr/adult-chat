# ターミナルチャットCLI（OpenRouterベース）

このCLIは、OpenRouterの`x-ai/grok-3-mini`モデルを使用して対話します。会話履歴は`data/history.json`に保存され、起動ごとに読み込まれます。

重要: 本リポジトリの同梱プロンプトは一般用途の安全な内容です。必要に応じて`prompts/system.txt`を利用者責任で差し替えてください。

## 前提

- Python 3.11+
- `uv` 実行環境（推奨）
- OpenRouter APIキー（環境変数`OPENROUTER_API_KEY`）

`env.local` ファイルに以下のように設定できます:

```
OPENROUTER_API_KEY=sk-or-xxxxx
HTTP_REFERER=https://example.com
X_TITLE=MyTerminalChat
OPENROUTER_TIMEOUT_SEC=60
OPENROUTER_MAX_RETRIES=3
OPENROUTER_BACKOFF_BASE=1.0
OPENROUTER_BACKOFF_FACTOR=2.0
OPENROUTER_BACKOFF_JITTER=0.25
```

## 実行方法

```
uv run -m ai_chat_cli.cli
```

コマンド:
- `/reset` 履歴のクリア
- `/exit` 終了
- `/sessions` または `/session list` 現在のセッション一覧
- `/session new <name>` 新規セッション作成+切替
- `/session use <name>` 既存セッションへ切替
- `/session rename <old> <new>` セッション名の変更
- `/session rm <name>` セッションの削除（`default`は不可）
- `/session export [<name>] [<path>]` セッション履歴を書き出し（省略時は現在セッション→`data/exports/<name>.json`）
- `/session import <name> <path>` 指定JSONをセッションとして取り込む
- `/prompts` または `/prompt list` プロンプト一覧
- `/prompt use <name>` プロンプト切替（`prompts/<name>.txt`）
- `/prompt show` 現在のプロンプト内容を表示
- `/prompt new <name>` 新規プロンプトファイルを作成
- `/prompt copy <src> <dst>` 既存プロンプトをコピー
- `/prompt rm <name>` プロンプトファイルを削除（`system`は不可）

## 構成
- `ai_chat_cli/` 本体（CLI、OpenRouter呼び出し、ロガー、保存）
- `prompts/*.txt` システムプロンプト（`/prompt use`で切替可能）
- `data/sessions/<name>.json` セッションごとの履歴
- `data/current_session.txt` 現在のセッション名
- `data/current_prompt.txt` 現在のプロンプト名
- `logs/dev.txt` 構造化ログ（JSON lines）

## ログ
開発モードでは`logs/dev.txt`にJSON構造化ログを書き出します。標準出力の会話表示とは分離されています。
