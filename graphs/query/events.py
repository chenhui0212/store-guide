from langgraph.config import get_stream_writer

from domain.chat import QueryAnswerDelta, QueryProgress, QueryStatus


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
