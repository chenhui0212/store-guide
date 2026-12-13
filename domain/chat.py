from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

AnswerType = Literal["text", "item_clarification"]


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
    answer_type: AnswerType = "text"


QueryStatus = Literal["queued", "running", "succeeded", "failed"]


@dataclass(frozen=True, slots=True)
class QueryProgress:
    status: QueryStatus
    message: str
    code: str = "success"


@dataclass(frozen=True, slots=True)
class QueryAnswerDelta:
    text: str
