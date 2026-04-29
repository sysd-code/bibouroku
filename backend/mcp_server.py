import sys
import tomllib
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

# config.toml からポートを読む
_CONFIG_FILE = Path(__file__).parent.parent / "config.toml"


def _load_base_url() -> str:
    if _CONFIG_FILE.exists():
        with open(_CONFIG_FILE, "rb") as f:
            config = tomllib.load(f)
    else:
        config = {}
    server = config.get("server", {})
    host = server.get("host", "127.0.0.1")
    port = server.get("port", 8030)
    return f"http://{host}:{port}/api"


BASE_URL = _load_base_url()

mcp = FastMCP("Bibouroku")


def _get(path: str, **params) -> dict | list:
    try:
        with httpx.Client(timeout=10) as client:
            r = client.get(f"{BASE_URL}{path}", params={k: v for k, v in params.items() if v is not None})
            r.raise_for_status()
            return r.json()
    except httpx.ConnectError:
        raise RuntimeError(f"Bibouroku サーバーに接続できません ({BASE_URL})")


def _post(path: str, body: dict | None = None) -> dict:
    try:
        with httpx.Client(timeout=10) as client:
            r = client.post(f"{BASE_URL}{path}", json=body or {})
            r.raise_for_status()
            return r.json()
    except httpx.ConnectError:
        raise RuntimeError(f"Bibouroku サーバーに接続できません ({BASE_URL})")


def _patch(path: str, body: dict) -> dict:
    try:
        with httpx.Client(timeout=10) as client:
            r = client.patch(f"{BASE_URL}{path}", json=body)
            r.raise_for_status()
            return r.json()
    except httpx.ConnectError:
        raise RuntimeError(f"Bibouroku サーバーに接続できません ({BASE_URL})")


# ---------- Tools ----------

@mcp.tool()
def list_todos(
    status: list[str] | None = None,
    q: str | None = None,
    days: int | None = None,
    sort_by: str = "updated_at",
    sort_order: str = "desc",
) -> str:
    """
    Todo一覧を取得する。

    Args:
        status: 絞り込むステータスのリスト（例: ["作業中", "依頼中"]）。
                有効値: 起票 / 作業中 / 依頼中 / pending / done / canceled
        q: タイトル・メモのテキスト検索
        days: 直近N日以内に更新されたものに絞り込む
        sort_by: ソートキー（updated_at / created_at / deadline / title）
        sort_order: asc / desc
    """
    params: dict = {"sort_by": sort_by, "sort_order": sort_order}
    if status:
        params["status"] = status
    if q:
        params["q"] = q
    if days is not None:
        params["changed_within_days"] = days

    try:
        with httpx.Client(timeout=10) as client:
            r = client.get(f"{BASE_URL}/todos", params=params)
            r.raise_for_status()
            todos = r.json()
    except httpx.ConnectError:
        return f"エラー: Bibouroku サーバーに接続できません ({BASE_URL})"

    if not todos:
        return "条件に一致する Todo はありません。"

    lines = [f"Todo一覧（{len(todos)}件）\n"]
    for t in todos:
        deadline = f" ⏰{t['deadline'][:16]}" if t.get("deadline") else ""
        memo = f"\n  メモ: {t['memo']}" if t.get("memo") else ""
        lines.append(f"[{t['status']}] {t['title']}{deadline}  (id: {t['id']}){memo}")
    return "\n".join(lines)


@mcp.tool()
def get_todo(id: str) -> str:
    """
    指定したIDのTodoを詳細情報（更新履歴含む）とともに取得する。

    Args:
        id: Todo の ID（16進数文字列）
    """
    try:
        data = _get(f"/todos/{id}")
    except RuntimeError as e:
        return f"エラー: {e}"

    c = data["current"]
    lines = [
        f"タイトル: {c['title']}",
        f"ステータス: {c['status']}",
        f"締め切り: {c['deadline'] or '未設定'}",
        f"メモ: {c['memo'] or '（なし）'}",
        f"作成日時: {c['created_at']}",
        f"更新日時: {c['updated_at']}",
        f"ID: {c['id']}",
    ]
    history = data.get("history", [])
    if history:
        lines.append(f"\n履歴（{len(history)}件）:")
        for h in reversed(history):
            s = h["snapshot"]
            lines.append(f"  v{h['version']} [{s['status']}] {s['title']}  ({h['saved_at'][:16]})")
    return "\n".join(lines)


@mcp.tool()
def create_todo(
    title: str,
    memo: str = "",
    status: str = "起票",
    deadline: str | None = None,
) -> str:
    """
    新しいTodoを作成する。

    Args:
        title: タイトル（必須）
        memo: メモ（任意）
        status: 初期ステータス。デフォルトは「起票」
        deadline: 締め切り日時。ISO8601形式（例: "2026-05-01T18:00:00"）
    """
    body = {"title": title, "memo": memo, "status": status}
    if deadline:
        body["deadline"] = deadline
    try:
        data = _post("/todos", body)
    except RuntimeError as e:
        return f"エラー: {e}"

    c = data["current"]
    return f"作成しました: 「{c['title']}」 [{c['status']}]  (id: {c['id']})"


@mcp.tool()
def update_todo(
    id: str,
    title: str | None = None,
    status: str | None = None,
    memo: str | None = None,
    deadline: str | None = None,
) -> str:
    """
    既存のTodoを更新する。指定したフィールドのみ変更される。

    Args:
        id: 更新対象の Todo ID
        title: 新しいタイトル
        status: 新しいステータス（起票 / 作業中 / 依頼中 / pending / done / canceled）
        memo: 新しいメモ
        deadline: 新しい締め切り（ISO8601形式）。クリアするには空文字列を渡す
    """
    body: dict = {}
    if title is not None:
        body["title"] = title
    if status is not None:
        body["status"] = status
    if memo is not None:
        body["memo"] = memo
    if deadline is not None:
        body["deadline"] = deadline or None

    if not body:
        return "変更するフィールドが指定されていません。"

    try:
        before = _get(f"/todos/{id}")
        data = _patch(f"/todos/{id}", body)
    except RuntimeError as e:
        return f"エラー: {e}"

    old_status = before["current"]["status"]
    c = data["current"]
    status_note = f" ({old_status} → {c['status']})" if old_status != c["status"] else ""
    return f"更新しました: 「{c['title']}」{status_note}  (id: {c['id']})"


@mcp.tool()
def undo_todo(id: str) -> str:
    """
    指定したTodoを1つ前の状態に戻す（Undo）。

    Args:
        id: Undo 対象の Todo ID
    """
    try:
        data = _post(f"/todos/{id}/undo")
    except RuntimeError as e:
        return f"エラー: {e}"

    c = data["current"]
    return f"Undo しました: 「{c['title']}」 [{c['status']}]  (id: {c['id']})"


@mcp.tool()
def get_report(days: int = 1) -> str:
    """
    直近N日以内に更新されたTodoをまとめた日報をMarkdown形式で返す。

    Args:
        days: 対象期間（日数）。デフォルト1（今日）
    """
    try:
        items = _get("/report", days=days)
    except RuntimeError as e:
        return f"エラー: {e}"

    from datetime import date
    today = date.today().strftime("%Y/%m/%d")

    if not items:
        return f"# 日報 {today}（直近{days}日）\n\n対象期間に更新された Todo はありません。"

    SECTIONS = [
        ("done",     "## 完了"),
        ("作業中",   "## 進行中（作業中）"),
        ("依頼中",   "## 依頼中"),
        ("pending",  "## pending"),
        ("起票",     "## 起票"),
        ("canceled", "## キャンセル"),
    ]

    lines = [f"# 日報 {today}（直近{days}日）", ""]
    for status, label in SECTIONS:
        group = [i for i in items if i["status"] == status]
        if not group:
            continue
        lines.append(label)
        for item in group:
            suffix = ""
            if item["created_in_period"]:
                suffix = "（新規）"
            elif item.get("status_from"):
                suffix = f"（{item['status_from']} → {item['status']}）"
            lines.append(f"- {item['title']}{suffix}")
            if item.get("memo") and item["memo"].strip():
                for l in item["memo"].strip().split("\n"):
                    lines.append(f"  {l}")
        lines.append("")

    return "\n".join(lines).rstrip()


if __name__ == "__main__":
    mcp.run()
