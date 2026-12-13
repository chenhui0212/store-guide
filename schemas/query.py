from datetime import datetime
from typing import Annotated
from uuid import UUID

from markdown_it import MarkdownIt
from pydantic import BaseModel, ConfigDict, StringConstraints, computed_field

from domain.chat import AnswerType, QueryStatus
from schemas.response import ApiResponse

_markdown = MarkdownIt("commonmark", {"html": False}).enable("table")


class AskRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class RenameSessionRequest(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class SessionInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class TurnInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: UUID
    task_id: UUID
    question: str
    answer: str
    answer_type: AnswerType
    created_at: datetime

    @computed_field
    @property
    def answer_html(self) -> str:
        return _markdown.render(self.answer)


class SessionList(ApiResponse):
    sessions: list[SessionInfo]
    has_more: bool


class QueryTaskAccepted(ApiResponse):
    task_id: UUID
    session_id: UUID


class QueryTaskStatus(ApiResponse):
    task_id: UUID
    status: QueryStatus
    turn: TurnInfo | None = None


class TurnList(ApiResponse):
    turns: list[TurnInfo]
    next_before_id: int | None
