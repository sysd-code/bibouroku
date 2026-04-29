from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
import uuid


STATUSES = ["起票", "作業中", "依頼中", "pending", "done", "canceled"]


class TodoData(BaseModel):
    id: str
    title: str
    status: str
    deadline: Optional[datetime] = None
    memo: Optional[str] = ""
    created_at: datetime
    updated_at: datetime


class HistoryEntry(BaseModel):
    version: int
    saved_at: datetime
    snapshot: TodoData


class TodoFile(BaseModel):
    current: TodoData
    history: list[HistoryEntry] = []


class TodoCreate(BaseModel):
    title: str = Field(..., min_length=1)
    deadline: Optional[datetime] = None
    memo: Optional[str] = ""
    status: str = "起票"


class TodoUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    deadline: Optional[datetime] = None
    memo: Optional[str] = None


class IndexEntry(BaseModel):
    id: str
    title: str
    status: str
    deadline: Optional[datetime] = None
    memo: Optional[str] = ""
    created_at: datetime
    updated_at: datetime


class Index(BaseModel):
    todos: list[IndexEntry] = []
