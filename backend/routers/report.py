from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Query
from pydantic import BaseModel

import storage

router = APIRouter(prefix="/api/report", tags=["report"])


class ReportItem(BaseModel):
    id: str
    title: str
    status: str
    status_from: Optional[str] = None
    memo: Optional[str] = ""
    deadline: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    created_in_period: bool


@router.get("", response_model=list[ReportItem])
def get_report(days: int = Query(default=1, ge=1, le=365)):
    from_dt = datetime.now() - timedelta(days=days)
    index = storage.list_todos()

    items = []
    for entry in index.todos:
        if entry.updated_at < from_dt:
            continue

        todo_file = storage.load_todo(entry.id)
        if todo_file is None:
            continue

        created_in_period = entry.created_at >= from_dt
        status_from = None

        if not created_in_period:
            period_history = [h for h in todo_file.history if h.saved_at >= from_dt]
            if period_history:
                oldest = min(period_history, key=lambda h: h.saved_at)
                if oldest.snapshot.status != todo_file.current.status:
                    status_from = oldest.snapshot.status

        items.append(ReportItem(
            id=entry.id,
            title=entry.title,
            status=entry.status,
            status_from=status_from,
            memo=entry.memo,
            deadline=entry.deadline,
            created_at=entry.created_at,
            updated_at=entry.updated_at,
            created_in_period=created_in_period,
        ))

    items.sort(key=lambda x: x.updated_at, reverse=True)
    return items
