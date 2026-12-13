from __future__ import annotations

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Lock
from typing import BinaryIO
from uuid import UUID, uuid4

from langgraph.graph import END, START
from langgraph.graph.state import CompiledStateGraph

import core.config as config
from core.exceptions import AppError, ServiceError
from domain.ingestion import IngestionTask
from graphs.callbacks.node_logging import NodeLoggingCallback
from graphs.ingestion.graph import build_ingestion_graph
from graphs.ingestion.node_progress import NodeProgressCallback
from infrastructure.storage.ingestion_task_store import ingestion_task_store
from schemas.ingestion import CompletedIngestionNode, IngestionGraph, IngestionTaskStatus

logger = logging.getLogger(__name__)
UPLOAD_CHUNK_SIZE = 1024 * 1024


class IngestionService:
    def __init__(self) -> None:
        self._in_flight_slots = BoundedSemaphore(config.MAX_IN_FLIGHT_TASKS)
        self._executor = ThreadPoolExecutor(max_workers=config.MAX_WORKERS, thread_name_prefix="ingestion")
        self._pending: dict[UUID, tuple[Future[None], TemporaryDirectory[str]]] = {}
        self._pending_lock = Lock()
        self._graph: CompiledStateGraph = build_ingestion_graph()

    def submit(self, file: BinaryIO, filename: str) -> UUID:
        filename = Path(filename.replace("\\", "/")).name
        if not filename or any(ord(char) < 32 or ord(char) == 127 for char in filename):
            raise ServiceError("invalid_filename", "文件名无效")
        if len(filename.encode("utf-8")) > 255:
            raise ServiceError("invalid_filename", "文件名过长")
        if Path(filename).suffix.lower() not in config.SUPPORTED_EXTENSIONS:
            raise ServiceError("unsupported_file_type", "暂不支持该文件格式")

        if not self._in_flight_slots.acquire(blocking=False):
            raise ServiceError("ingestion_queue_full", "导入任务队列已满，请稍后重试")

        task_id = uuid4()
        directory = None
        try:
            directory = TemporaryDirectory(prefix="store-guide-ingestion-")
            path = Path(directory.name) / filename
            self._save_file(file, path)
            ingestion_task_store.save(IngestionTask(task_id=task_id))
            try:
                with self._pending_lock:
                    future = self._executor.submit(self._run, task_id, path, directory)
                    self._pending[task_id] = (future, directory)
            except Exception:
                ingestion_task_store.delete(task_id)
                raise
        except Exception:
            self._in_flight_slots.release()
            if directory is not None:
                directory.cleanup()
            raise

        return task_id

    def cancel(self, task_id: UUID) -> None:
        with self._pending_lock:
            if ingestion_task_store.get(task_id) is None:
                raise ServiceError("task_not_found", "导入任务不存在")
            pending = self._pending.get(task_id)
            if pending is None or not pending[0].cancel():
                raise ServiceError("task_not_cancellable", "只有排队中的任务可以取消")
            _, directory = self._pending.pop(task_id)
            ingestion_task_store.delete(task_id)

        try:
            directory.cleanup()
        finally:
            self._in_flight_slots.release()

    def get(self, task_id: UUID) -> IngestionTaskStatus:
        task = ingestion_task_store.get(task_id)
        if task is None:
            raise ServiceError("task_not_found", "导入任务不存在")

        response = IngestionTaskStatus(
            task_id=task_id,
            status=task.status,
            stage=task.stage,
            stage_detail=task.stage_detail,
            completed_nodes=[
                CompletedIngestionNode(name=name, duration_seconds=duration)
                for name, duration in task.completed_nodes
            ],
            total_execution_seconds=sum(duration for _, duration in task.completed_nodes),
        )
        if task.failure is not None:
            response.code, response.message = task.failure
        return response

    def close(self) -> None:
        self._executor.shutdown(wait=True)

    def get_graph(self) -> IngestionGraph:
        graph = self._graph.get_graph().to_json()
        nodes = [node for node in graph["nodes"] if node["id"] not in (START, END)]
        node_ids = {node["id"] for node in nodes}
        edges = [
            edge for edge in graph["edges"]
            if edge["source"] in node_ids and edge["target"] in node_ids
        ]
        for node in nodes:
            node["label"] = node.get("metadata", {}).get("label", node["id"])
        return IngestionGraph.model_validate({"nodes": nodes, "edges": edges})

    @staticmethod
    def _save_file(file: BinaryIO, path: Path) -> None:
        size = 0
        with path.open("xb") as output:
            while chunk := file.read(UPLOAD_CHUNK_SIZE):
                size += len(chunk)
                if size > config.MAX_FILE_SIZE:
                    raise ServiceError("file_too_large", "文件超过大小限制")
                output.write(chunk)
        if not size:
            raise ServiceError("empty_file", "文件不能为空")

    def _run(self, task_id: UUID, path: Path, directory: TemporaryDirectory[str]) -> None:
        with self._pending_lock:
            self._pending.pop(task_id, None)
        try:
            with directory:
                ingestion_task_store.update(task_id, status="running")
                self._graph.invoke(
                    {"file_path": str(path), "task_id": task_id},
                    config={"callbacks": [NodeLoggingCallback(), NodeProgressCallback()]},
                )
        except Exception as e:
            logger.exception("导入任务失败: task_id=%s", task_id)
            failure = {"status": "failed", "stage_detail": None, "failure": ("ingestion_failed", "文档导入失败")}
            if isinstance(e, AppError):
                failure["stage"] = e.node_name
            ingestion_task_store.update(task_id, **failure)
        else:
            ingestion_task_store.update(task_id, status="succeeded", stage=None, stage_detail=None)
        finally:
            self._in_flight_slots.release()
