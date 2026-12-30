from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, HTTPException, Query

import storage
from models import TodoCreate, TodoUpdate, TodoFile, IndexEntry, STATUSES

router = APIRouter(prefix="/api/todos", tags=["todos"])


@router.get("", response_model=list[IndexEntry])
def get_todos(
    status: Optional[list[str]] = Query(default=None),
    q: Optional[str] = None,
    created_from: Optional[datetime] = None,
    created_to: Optional[datetime] = None,
    deadline_from: Optional[datetime] = None,
    deadline_to: Optional[datetime] = None,
    changed_within_days: Optional[int] = None,
    sort_by: str = "updated_at",
    sort_order: str = "desc",
):
    index = storage.list_todos()
    todos = index.todos

    if status:
        todos = [t for t in todos if t.status in status]
    if q:
        q_lower = q.lower()
        matched = []
        for t in todos:
            todo_file = storage.load_todo(t.id)
            if todo_file and (
                q_lower in todo_file.current.title.lower()
                or q_lower in (todo_file.current.memo or "").lower()
            ):
                matched.append(t)
        todos = matched
    if created_from:
        todos = [t for t in todos if t.created_at >= created_from]
    if created_to:
        todos = [t for t in todos if t.created_at <= created_to]
    if deadline_from or deadline_to:
        # 締め切り未設定は除外
        todos = [t for t in todos if t.deadline is not None]
        if deadline_from:
            todos = [t for t in todos if t.deadline >= deadline_from]
        if deadline_to:
            todos = [t for t in todos if t.deadline <= deadline_to]
    if changed_within_days is not None:
        cutoff = datetime.now() - timedelta(days=changed_within_days)
        todos = [t for t in todos if t.updated_at >= cutoff]

    reverse = sort_order == "desc"
    sort_key = sort_by if sort_by in ("updated_at", "created_at", "deadline", "title", "status") else "updated_at"

    def _sort_val(t):
        val = getattr(t, sort_key, None)
        if val is None:
            return datetime.min if sort_key in ("updated_at", "created_at", "deadline") else ""
        return val

    todos = sorted(todos, key=_sort_val, reverse=reverse)
    return todos


@router.get("/{todo_id}", response_model=TodoFile)
def get_todo(todo_id: str):
    todo_file = storage.load_todo(todo_id)
    if todo_file is None:
        raise HTTPException(status_code=404, detail="Todo not found")
    return todo_file


@router.post("", status_code=201, response_model=TodoFile)
def create_todo(body: TodoCreate):
    if body.status not in STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status: {body.status}")
    todo_file = storage.create_todo(
        title=body.title,
        deadline=body.deadline,
        memo=body.memo or "",
        status=body.status,
    )
    return todo_file


@router.patch("/{todo_id}", response_model=TodoFile)
def update_todo(todo_id: str, body: TodoUpdate):
    if body.status is not None and body.status not in STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status: {body.status}")
    # 未指定の項目は変更しない。明示的な null は、空にできる deadline でのみ有効とする
    updates = {
        k: v for k, v in body.model_dump(exclude_unset=True).items()
        if v is not None or k == "deadline"
    }
    todo_file = storage.update_todo(todo_id, **updates)
    if todo_file is None:
        raise HTTPException(status_code=404, detail="Todo not found")
    return todo_file


@router.post("/{todo_id}/undo", response_model=TodoFile)
def undo_todo(todo_id: str):
    todo_file = storage.undo_todo(todo_id)
    if todo_file is None:
        raise HTTPException(status_code=404, detail="Todo not found or no history")
    return todo_file


@router.post("/{todo_id}/history/{version}/restore", response_model=TodoFile)
def restore_todo(todo_id: str, version: int):
    todo_file = storage.restore_todo(todo_id, version)
    if todo_file is None:
        raise HTTPException(status_code=404, detail="Todo or version not found")
    return todo_file


@router.get("/{todo_id}/history")
def get_history(todo_id: str):
    todo_file = storage.load_todo(todo_id)
    if todo_file is None:
        raise HTTPException(status_code=404, detail="Todo not found")
    return todo_file.history
