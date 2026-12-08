from collections.abc import Callable, Iterator
from contextlib import contextmanager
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
    answer_preview: str = ""
    expires_at: float | None = None


class InMemoryQueryTaskStore:
    def __init__(self) -> None:
        self._tasks: dict[QueryTaskKey, _Task] = {}
        self._subscribers: dict[QueryTaskKey, set[Callable[[], None]]] = {}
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

    @contextmanager
    def subscribe(self, key: QueryTaskKey, notify: Callable[[], None]) -> Iterator[None]:
        with self._lock:
            self._subscribers.setdefault(key, set()).add(notify)
        try:
            yield
        finally:
            with self._lock:
                subscribers = self._subscribers[key]
                subscribers.remove(notify)
                if not subscribers:
                    del self._subscribers[key]

    def update(self, key: QueryTaskKey, progress: QueryProgress) -> None:
        expires_at = monotonic() + _RETENTION_SECONDS if progress.status in {"succeeded", "failed"} else None
        with self._lock:
            task = self._tasks.get(key)
            if task is not None and task.expires_at is None:
                updated = replace(
                    task,
                    progress=progress,
                    expires_at=expires_at,
                    answer_preview=task.answer_preview if expires_at is None else "",
                )
                self._set_task(key, updated)

    def append_answer(self, key: QueryTaskKey, text: str) -> None:
        with self._lock:
            task = self._tasks.get(key)
            if task is not None and task.expires_at is None:
                self._set_task(key, replace(task, answer_preview=task.answer_preview + text))

    def remove_session(self, user_id: UUID, session_id: UUID) -> None:
        with self._lock:
            keys = [key for key, task in self._tasks.items() if key[0] == user_id and task.session_id == session_id]
            for key in keys:
                del self._tasks[key]
                self._notify_subscribers(key)

    def _set_task(self, key: QueryTaskKey, task: _Task) -> None:
        self._tasks[key] = task
        self._notify_subscribers(key)

    def _notify_subscribers(self, key: QueryTaskKey) -> None:
        for notify in self._subscribers.get(key, ()):
            notify()


query_task_store = InMemoryQueryTaskStore()
