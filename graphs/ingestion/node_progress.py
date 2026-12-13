from time import perf_counter
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler

from infrastructure.storage.ingestion_task_store import ingestion_task_store


class NodeProgressCallback(BaseCallbackHandler):
    """更新任务状态"""

    def __init__(self) -> None:
        self._task_id: UUID | None = None
        self._graph_run_id: UUID | None = None
        self._running_nodes: dict[UUID, tuple[str, float]] = {}

    def on_chain_start(
            self,
            serialized: dict[str, Any] | None,
            inputs: Any,
            *,
            run_id: UUID,
            parent_run_id: UUID | None = None,
            metadata: dict[str, Any] | None = None,
            **kwargs: Any,
    ) -> None:
        if self._task_id is None:
            self._task_id = inputs["task_id"]
            self._graph_run_id = run_id
            return

        node_name = (metadata or {}).get("langgraph_node")
        if parent_run_id != self._graph_run_id or not node_name:
            return

        self._running_nodes[run_id] = (node_name, perf_counter())
        ingestion_task_store.update(self._task_id, stage=node_name, stage_detail=None)

    def on_chain_end(self, outputs: Any, *, run_id: UUID, **kwargs: Any) -> None:
        record = self._running_nodes.pop(run_id, None)
        if record is None:
            return

        node_name, started_at = record
        elapsed = perf_counter() - started_at
        ingestion_task_store.record_completed_node(self._task_id, node_name, elapsed)

    def on_chain_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        self._running_nodes.pop(run_id, None)
