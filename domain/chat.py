from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class ChatSession:
    session_id: UUID
    user_id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class ChatTurn:
    id: int
    session_id: UUID
    task_id: UUID
    question: str
    answer: str
    created_at: datetime
