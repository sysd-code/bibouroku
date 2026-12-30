# Bibouroku

シンプルなTodo管理アプリです。
MCP経由でClaude codeからTodo管理できつつ、WebUIでカンバンっぽくも管理できるようにしています。

## 特徴

- ステータス別カンバンボード（ドラッグ&ドロップでステータス変更）
- 更新履歴の保存とUndo機能
- テキスト・ステータス・日付でのフィルター・ソート
- カードホバーでタイトル・メモ全文をツールチップ表示
- 日報生成機能（直近N日の更新Todoをステータス別にまとめてMarkdown出力・コピー）
- データはJSONファイルで管理（DBなし）
- 実行時のビルド不要・外部 CDN への接続なし（静的資産を同梱）

## 技術スタック

- **Backend**: Python / FastAPI
- **Frontend**: Vanilla JS + Tailwind CSS + Sortable.js（`frontend/vendor/` に同梱）
- **データ保存**: JSON（1 Todo = 1ファイル）

## セットアップ

```bash
git clone <repo>
cd bibouroku
python -m venv .venv

# Windows
.venv\Scripts\pip install -r requirements.txt

# Mac / Linux
.venv/bin/pip install -r requirements.txt
```

## 起動

```bash
# Windows
.venv\Scripts\python run.py

# Mac / Linux
.venv/bin/python run.py
```

ブラウザで http://127.0.0.1:8030 を開く

## 設定

`config.toml` でホストとポートを変更できます。

```toml
[server]
host = "127.0.0.1"
port = 8030
```

## フロントエンドの変更

`frontend/index.html` や `frontend/app.js` で Tailwind のクラスを追加・変更したときだけ、CSS を再生成してください（Node.js が必要）。

```bash
npx tailwindcss@3.4.17 --content "./frontend/index.html,./frontend/app.js" -o frontend/vendor/tailwind.css --minify
```

## データ構造

```
data/
├── index.json        # 全Todoのメタ情報（一覧表示・検索用）
└── todos/
    └── {id}.json     # Todo本体（current + 更新履歴）
```

各Todoファイルには現在の状態と全更新履歴がまとめて保存されます。

## Claude MCP サーバー

`backend/mcp_server.py` を MCP サーバーとして登録すると、Claude から直接 Todo を操作できます。  
**前提: Web サーバー (`run.py`) が起動していること。**

### グローバル登録（全プロジェクトで使用可能）

```bash
# Windows
claude mcp add --transport stdio --scope user bibouroku -- \
  C:\path\to\bibouroku\.venv\Scripts\python.exe \
  C:\path\to\bibouroku\backend\mcp_server.py

# Mac / Linux
claude mcp add --transport stdio --scope user bibouroku -- \
  /path/to/bibouroku/.venv/bin/python \
  /path/to/bibouroku/backend/mcp_server.py
```

### 登録確認

```bash
claude mcp list
```

### 利用可能なツール

| ツール | 説明 |
|---|---|
| `list_todos` | 一覧取得（status / q / days でフィルタ可） |
| `get_todo` | 1件詳細（履歴含む） |
| `create_todo` | 新規作成 |
| `update_todo` | 更新（ステータス変更含む） |
| `undo_todo` | 1つ前の状態に戻す |
| `get_report` | 直近N日の日報を Markdown で生成 |

## API

| Method | Path | 内容 |
|--------|------|------|
| GET | `/api/todos` | 一覧取得 |
| GET | `/api/todos/{id}` | 1件取得 |
| POST | `/api/todos` | 作成 |
| PATCH | `/api/todos/{id}` | 更新 |
| POST | `/api/todos/{id}/undo` | 1つ前の状態に戻す |
| GET | `/api/todos/{id}/history` | 履歴一覧 |
| POST | `/api/todos/{id}/history/{version}/restore` | 指定バージョンに復元 |
| GET | `/api/report?days=N` | 直近N日に更新されたTodoを日報用に取得 |

API 定義（OpenAPI）: http://127.0.0.1:8030/openapi.json （Swagger UI は外部 CDN を使うため無効化しています）
