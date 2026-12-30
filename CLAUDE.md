# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 起動

```bash
.venv\Scripts\python run.py       # Windows
.venv/bin/python run.py           # Mac/Linux
```

`run.py` は起動前に `backend/__pycache__` を削除し、`backend/` を `sys.path` 先頭に追加してから `main.app` を直接インポートして uvicorn を起動する。`uvicorn.run("module:app", reload=True)` 形式は使わない（サブプロセスが sys.path を引き継がず古い .pyc を読み込む問題があるため）。

## アーキテクチャ

### データフロー

```
frontend/app.js  →  GET/POST/PATCH /api/todos/*
                 →  backend/routers/todos.py
                 →  backend/storage.py
                 →  data/index.json  (メタ情報、一覧表示用)
                 →  data/todos/{id}.json  (current + history 全量)
```

### ストレージ二層構造

- `data/index.json`: `IndexEntry` の配列。一覧取得・フィルター・ソートはここだけで完結する。`memo` フィールドも含む（カードプレビュー用）。
- `data/todos/{id}.json`: `TodoFile` 形式。`current`（最新状態）と `history`（スナップショット配列）を持つ。

### 履歴管理（スナップショット埋め込み方式）

更新時: `current` を `history` にpush → `current` を上書き保存  
undo: `history` 末尾をpopして `current` に戻す  
restore: 指定バージョンを `current` に戻す（その前の `current` を `history` にpush）

### index.json の整合性

- `storage.save_todo()` が呼ばれるたびに `_update_index_entry()` でインデックスを更新
- サーバー起動時に `storage.rebuild_index()` を実行（全todoファイルから再構築）
- フィールドを IndexEntry に追加した場合は `rebuild_index()` で既存データを移行できる

### インポート規則

`backend/` 配下のモジュールは `import storage`・`from models import ...` のようにフラットにインポートする。`run.py` が `sys.path.insert(0, BACKEND_DIR)` を行うため、`backend.storage` のようなパッケージパスは使わない。

### フロントエンド

外部 CDN は使わず、Tailwind CSS 3.4.17（生成済み CSS）と Sortable.js 1.15.2 を `frontend/vendor/` に同梱。実行時のビルドは不要だが、Tailwind のクラスを追加・変更したら `npx tailwindcss@3.4.17 --content "./frontend/index.html,./frontend/app.js" -o frontend/vendor/tailwind.css --minify` で CSS を再生成する（クラス名は動的に組み立てず完全な文字列で書く）。`frontend/app.js` が ES modules で動作し、`/api/todos` から IndexEntry を取得してカンバンカードを描画する。個別 Todo の詳細（history など）は編集モーダルを開いたときに `/api/todos/{id}` を取得する。

## 設定

`config.toml`（省略時はデフォルト値を使用）:

```toml
[server]
host = "127.0.0.1"
port = 8030
```

## ステータス定義

`models.py` の `STATUSES` リストで管理: `["起票", "作業中", "依頼中", "pending", "done", "canceled"]`  
`canceled` が論理削除に相当。物理削除エンドポイントは存在しない。

## MCP サーバー

### 概要

`backend/mcp_server.py` が MCP サーバー本体。Web サーバー（`run.py`）の REST API を `httpx` 経由で呼ぶため、**Web サーバーが起動していること**が前提。

### 登録方法

```bash
claude mcp add --transport stdio --scope user bibouroku -- \
  C:\path\to\bibouroku\.venv\Scripts\python.exe \
  C:\path\to\bibouroku\backend\mcp_server.py
```

詳細は README.md の「Claude MCP サーバー」セクションを参照。

### 利用可能なツール

| ツール | 説明 |
|---|---|
| `list_todos` | 一覧取得（status / q / days でフィルタ可） |
| `get_todo` | 1件詳細（history 含む） |
| `create_todo` | 新規作成 |
| `update_todo` | 更新（ステータス変更含む） |
| `undo_todo` | 1つ前の状態に戻す |
| `get_report` | 直近N日の日報を Markdown で返す |

### 動作確認

```bash
# MCP Inspector でテスト（Web サーバーを先に起動しておくこと）
.venv\Scripts\python run.py          # 別ターミナルで Web サーバー起動
.venv\Scripts\mcp dev backend\mcp_server.py  # Inspector 起動
```

Claude Code で `/mcp` を実行すると `bibouroku` サーバーの接続状態を確認できる。
