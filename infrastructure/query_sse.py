import json
from asyncio import Event, get_running_loop, wait_for
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from infrastructure.schema.chat_history import ChatTurn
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
    previous_progress = None
    previous_preview = ""
    loop = get_running_loop()
    changed = Event()

    def notify() -> None:
        try:
            loop.call_soon_threadsafe(changed.set)
        except RuntimeError:
            # 客户端所在的事件循环已经关闭
            pass

    with query_task_store.subscribe(key, notify):
        while True:
            # 先清除通知，再读取快照，避免漏掉读取期间的更新。
            changed.clear()
            task = query_task_store.get(key)
            if task is None:
                status = QueryTaskStatus(
                    task_id=task_id, status="failed", code="query_task_not_found", message="查询任务不存在或状态已过期",
                )
                yield f"event: status\ndata: {status.model_dump_json(exclude_none=True)}\n\n"
                return

            if task.progress is not previous_progress:
                status = await _read_status(key, task.session_id, task.progress)
                previous_progress = task.progress
                yield f"event: status\ndata: {status.model_dump_json(exclude_none=True)}\n\n"
                if status.status in {"succeeded", "failed"}:
                    return

            if task.answer_preview != previous_preview:
                data = json.dumps({
                    "text": task.answer_preview[len(previous_preview):],
                    "append": bool(previous_preview),
                }, ensure_ascii=False)
                previous_preview = task.answer_preview
                yield f"event: answer_preview\ndata: {data}\n\n"

            try:
                await wait_for(changed.wait(), timeout=15)
            except TimeoutError:
                yield ": keep-alive\n\n"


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
