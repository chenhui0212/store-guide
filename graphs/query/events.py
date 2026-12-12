from dataclasses import dataclass
from typing import Literal

from langgraph.config import get_stream_writer

QueryStatus = Literal["queued", "running", "succeeded", "failed"]


@dataclass(frozen=True, slots=True)
class QueryProgress:
    status: QueryStatus
    message: str
    code: str = "success"


@dataclass(frozen=True, slots=True)
class QueryAnswerDelta:
    text: str


def report_query_progress(status: QueryStatus, message: str) -> None:
    _emit(QueryProgress(status, message))


def report_answer_delta(text: str) -> None:
    _emit(QueryAnswerDelta(text))


def _emit(event: QueryProgress | QueryAnswerDelta) -> None:
    try:
        writer = get_stream_writer()
    except (RuntimeError, KeyError):
        return
    writer(event)
