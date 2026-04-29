import json
from datetime import datetime
from pathlib import Path
from typing import Optional
import uuid

from models import TodoData, TodoFile, HistoryEntry, Index, IndexEntry

DATA_DIR = Path(__file__).parent.parent / "data"
TODOS_DIR = DATA_DIR / "todos"
INDEX_FILE = DATA_DIR / "index.json"


def _ensure_dirs():
    TODOS_DIR.mkdir(parents=True, exist_ok=True)


def _todo_path(todo_id: str) -> Path:
    return TODOS_DIR / f"{todo_id}.json"


def _load_index() -> Index:
    if not INDEX_FILE.exists():
        return Index()
    return Index.model_validate_json(INDEX_FILE.read_text(encoding="utf-8"))


def _save_index(index: Index):
    INDEX_FILE.write_text(
        index.model_dump_json(indent=2), encoding="utf-8"
    )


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


def load_todo(todo_id: str) -> Optional[TodoFile]:
    path = _todo_path(todo_id)
    if not path.exists():
        return None
    return TodoFile.model_validate_json(path.read_text(encoding="utf-8"))


def save_todo(todo_file: TodoFile):
    _ensure_dirs()
    path = _todo_path(todo_file.current.id)
    path.write_text(todo_file.model_dump_json(indent=2), encoding="utf-8")
    _update_index_entry(todo_file.current)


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


def undo_todo(todo_id: str) -> Optional[TodoFile]:
    todo_file = load_todo(todo_id)
    if todo_file is None or not todo_file.history:
        return None

    last = todo_file.history.pop()
    todo_file.current = last.snapshot
    save_todo(todo_file)
    return todo_file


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


def list_todos() -> Index:
    return _load_index()
