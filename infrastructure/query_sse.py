from asyncio import sleep
from collections.abc import AsyncIterator
from time import monotonic
from uuid import UUID

from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from core.chat_history import ChatTurn
from core.exceptions import ServiceError
from core.graphs.query.events import QueryProgress
from infrastructure.storage.postgres_chat_store import get_chat_history_store
from infrastructure.storage.query_task_store import QueryTaskKey, query_task_store
from schema.query import QueryTaskStatus, TurnInfo


def stream_query_status(user_id: UUID, task_id: UUID) -> StreamingResponse:
    return StreamingResponse(
        _status_events((user_id, task_id)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-store", "X-Accel-Buffering": "no"},
    )


async def _status_events(key: QueryTaskKey) -> AsyncIterator[str]:
    _, task_id = key
    previous = None
    last_sent = monotonic()
    while True:
        task = query_task_store.get(key)
        if task is None or task.progress is not previous:
            if task is None:
                status = QueryTaskStatus(
                    task_id=task_id, status="failed", code="query_task_not_found", message="查询任务不存在或状态已过期",
                )
            else:
                status = await _read_status(key, task.session_id, task.progress)
                previous = task.progress
            yield f"event: status\ndata: {status.model_dump_json(exclude_none=True)}\n\n"
            if status.status in {"succeeded", "failed"}:
                return
            last_sent = monotonic()
        elif monotonic() - last_sent >= 15:
            yield ": keep-alive\n\n"
            last_sent = monotonic()
        await sleep(0.2)


async def _read_status(key: QueryTaskKey, session_id: UUID, progress: QueryProgress) -> QueryTaskStatus:
    user_id, task_id = key
    if progress.status != "succeeded":
        return QueryTaskStatus(task_id=task_id, status=progress.status, message=progress.message, code=progress.code)

    try:
        turn = await run_in_threadpool(_read_turn, user_id, session_id, task_id)
        if turn is None:
            raise ServiceError("chat_storage_error", "会话记录保存失败")
    except ServiceError as error:
        return QueryTaskStatus(task_id=task_id, status="failed", message=error.message, code=error.code)

    return QueryTaskStatus(
        task_id=task_id, status="succeeded", message="回复已生成", turn=TurnInfo.model_validate(turn),
    )


def _read_turn(user_id: UUID, session_id: UUID, task_id: UUID) -> ChatTurn | None:
    return get_chat_history_store().get_turn(session_id, task_id, user_id=user_id)
