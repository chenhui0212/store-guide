from dataclasses import replace
from threading import Lock
from typing import Any
from uuid import UUID

from infrastructure.schema.ingestion_task import IngestionTask


class InMemoryIngestionTaskStore:
    def __init__(self) -> None:
        self._tasks: dict[UUID, IngestionTask] = {}
        self._lock = Lock()

    def get(self, task_id: UUID) -> IngestionTask | None:
        return self._tasks.get(task_id)

    def save(self, task: IngestionTask) -> None:
        with self._lock:
            self._tasks[task.task_id] = task

    def delete(self, task_id: UUID) -> None:
        with self._lock:
            self._tasks.pop(task_id, None)

    def update(self, task_id: UUID, **changes: Any) -> None:
        with self._lock:
            self._tasks[task_id] = replace(self._tasks[task_id], **changes)

    def record_completed_node(self, task_id: UUID, node_name: str, duration_seconds: float) -> None:
        with self._lock:
            task = self._tasks[task_id]
            self._tasks[task_id] = replace(
                task,
                completed_nodes=task.completed_nodes + ((node_name, duration_seconds),),
            )


task_store = InMemoryIngestionTaskStore()
