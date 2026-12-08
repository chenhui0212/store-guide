from dataclasses import dataclass
from typing import Literal

from langgraph.config import get_stream_writer

QueryStatus = Literal["queued", "running", "succeeded", "failed"]


@dataclass(frozen=True, slots=True)
class QueryProgress:
    status: QueryStatus
    message: str
    code: str = "success"


def report_query_progress(status: QueryStatus, message: str) -> None:
    try:
        writer = get_stream_writer()
    except (RuntimeError, KeyError):
        return
    writer(QueryProgress(status, message))
