import os
import threading
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Optional
import uuid

from models import TodoData, TodoFile, HistoryEntry, Index, IndexEntry

DATA_DIR = Path(__file__).parent.parent / "data"
TODOS_DIR = DATA_DIR / "todos"
INDEX_FILE = DATA_DIR / "index.json"

# 書き込みは Web サーバーの1プロセスに集約される（MCP も REST API 経由）ため、
# プロセス内ロックで足りる。uvicorn を複数 worker で動かす場合はファイルロックが必要。
_lock = threading.RLock()


def _synchronized(func):
    """読み込み〜保存の全体を排他する。Windows では読み取り中のファイルを
    置換できないため、読み取り専用の関数にも付ける。"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        with _lock:
            return func(*args, **kwargs)
    return wrapper


def _write_atomic(path: Path, text: str):
    """一時ファイルに書いてから置換し、書きかけのファイルが残らないようにする。"""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _ensure_dirs():
    TODOS_DIR.mkdir(parents=True, exist_ok=True)


def _todo_path(todo_id: str) -> Path:
    return TODOS_DIR / f"{todo_id}.json"


def _load_index() -> Index:
    if not INDEX_FILE.exists():
        return Index()
    return Index.model_validate_json(INDEX_FILE.read_text(encoding="utf-8"))


def _save_index(index: Index):
    _write_atomic(INDEX_FILE, index.model_dump_json(indent=2))


def _update_index_entry(todo: TodoData):
    index = _load_index()
    entry = IndexEntry(
        id=todo.id,
        title=todo.title,
        status=todo.status,
        deadline=todo.deadline,
        memo=todo.memo,
        created_at=todo.created_at,
        updated_at=todo.updated_at,
    )
    index.todos = [t for t in index.todos if t.id != todo.id]
    index.todos.append(entry)
    _save_index(index)


def _remove_index_entry(todo_id: str):
    index = _load_index()
    index.todos = [t for t in index.todos if t.id != todo_id]
    _save_index(index)


@_synchronized
def load_todo(todo_id: str) -> Optional[TodoFile]:
    path = _todo_path(todo_id)
    if not path.exists():
        return None
    return TodoFile.model_validate_json(path.read_text(encoding="utf-8"))


@_synchronized
def save_todo(todo_file: TodoFile):
    _ensure_dirs()
    path = _todo_path(todo_file.current.id)
    _write_atomic(path, todo_file.model_dump_json(indent=2))
    _update_index_entry(todo_file.current)


@_synchronized
def create_todo(title: str, deadline=None, memo: str = "", status: str = "起票") -> TodoFile:
    now = datetime.now()
    todo = TodoData(
        id=uuid.uuid4().hex,
        title=title,
        status=status,
        deadline=deadline,
        memo=memo,
        created_at=now,
        updated_at=now,
    )
    todo_file = TodoFile(current=todo, history=[])
    save_todo(todo_file)
    return todo_file


@_synchronized
def update_todo(todo_id: str, **kwargs) -> Optional[TodoFile]:
    todo_file = load_todo(todo_id)
    if todo_file is None:
        return None

    # Push current to history before updating
    next_version = len(todo_file.history) + 1
    todo_file.history.append(
        HistoryEntry(
            version=next_version,
            saved_at=datetime.now(),
            snapshot=todo_file.current.model_copy(),
        )
    )

    updated = todo_file.current.model_copy(update={**kwargs, "updated_at": datetime.now()})
    todo_file.current = updated
    save_todo(todo_file)
    return todo_file


@_synchronized
def undo_todo(todo_id: str) -> Optional[TodoFile]:
    todo_file = load_todo(todo_id)
    if todo_file is None or not todo_file.history:
        return None

    last = todo_file.history.pop()
    todo_file.current = last.snapshot
    save_todo(todo_file)
    return todo_file


@_synchronized
def restore_todo(todo_id: str, version: int) -> Optional[TodoFile]:
    todo_file = load_todo(todo_id)
    if todo_file is None:
        return None

    target = next((h for h in todo_file.history if h.version == version), None)
    if target is None:
        return None

    # Push current to history before restoring
    next_version = len(todo_file.history) + 1
    todo_file.history.append(
        HistoryEntry(
            version=next_version,
            saved_at=datetime.now(),
            snapshot=todo_file.current.model_copy(),
        )
    )
    todo_file.current = target.snapshot.model_copy(update={"updated_at": datetime.now()})
    save_todo(todo_file)
    return todo_file


@_synchronized
def rebuild_index():
    """全todoファイルからindex.jsonを再構築する。フィールド追加時の移行に使用。"""
    _ensure_dirs()
    entries = []
    for path in TODOS_DIR.glob("*.json"):
        try:
            todo_file = TodoFile.model_validate_json(path.read_text(encoding="utf-8"))
            t = todo_file.current
            entries.append(IndexEntry(
                id=t.id,
                title=t.title,
                status=t.status,
                deadline=t.deadline,
                memo=t.memo,
                created_at=t.created_at,
                updated_at=t.updated_at,
            ))
        except Exception:
            pass
    index = Index(todos=entries)
    _save_index(index)


@_synchronized
def list_todos() -> Index:
    return _load_index()
