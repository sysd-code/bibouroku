# Bibouroku

シンプルなTodo管理アプリです。

## 特徴

- ステータス別カンバンボード（ドラッグ&ドロップでステータス変更）
- 更新履歴の保存とUndo機能
- テキスト・ステータス・日付でのフィルター・ソート
- カードホバーでタイトル・メモ全文をツールチップ表示
- 日報生成機能（直近N日の更新Todoをステータス別にまとめてMarkdown出力・コピー）
- データはJSONファイルで管理（DBなし）
- ビルド不要のフロントエンド

## 技術スタック

- **Backend**: Python / FastAPI
- **Frontend**: Vanilla JS + Tailwind CSS (CDN) + Sortable.js (CDN)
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

## データ構造

```
data/
├── index.json        # 全Todoのメタ情報（一覧表示・検索用）
└── todos/
    └── {id}.json     # Todo本体（current + 更新履歴）
```

各Todoファイルには現在の状態と全更新履歴がまとめて保存されます。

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

APIドキュメント（Swagger UI）: http://127.0.0.1:8030/docs
