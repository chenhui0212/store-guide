from dataclasses import dataclass, replace
from threading import Lock
from time import monotonic
from uuid import UUID

from core.graphs.query.events import QueryProgress

QueryTaskKey = tuple[UUID, UUID]
_RETENTION_SECONDS = 900


@dataclass(frozen=True, slots=True)
class _Task:
    session_id: UUID
    progress: QueryProgress
    expires_at: float | None = None


class InMemoryQueryTaskStore:
    def __init__(self) -> None:
        self._tasks: dict[QueryTaskKey, _Task] = {}
        self._lock = Lock()

    def register(self, key: QueryTaskKey, session_id: UUID) -> None:
        with self._lock:
            now = monotonic()
            self._tasks = {
                task_key: task for task_key, task in self._tasks.items()
                if task.expires_at is None or task.expires_at > now
            }
            self._tasks[key] = _Task(session_id, QueryProgress("queued", "等待处理"))

    def get(self, key: QueryTaskKey) -> _Task | None:
        with self._lock:
            task = self._tasks.get(key)
            if task is None:
                return None
            if task.expires_at is not None and task.expires_at <= monotonic():
                del self._tasks[key]
                return None
            return task

    def update(self, key: QueryTaskKey, progress: QueryProgress) -> None:
        expires_at = monotonic() + _RETENTION_SECONDS if progress.status in {"succeeded", "failed"} else None
        with self._lock:
            task = self._tasks.get(key)
            if task is not None and task.expires_at is None:
                self._tasks[key] = replace(task, progress=progress, expires_at=expires_at)


query_task_store = InMemoryQueryTaskStore()
