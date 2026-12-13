from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from uuid import UUID

from tqdm import tqdm

from infrastructure.storage.ingestion_task_store import ingestion_task_store

_STAGES = {
    "Layout Predict": ("版面分析", "页"),
    "Two Step Extraction": ("页面内容提取", "页"),
    "VLM Predict": ("模型推理", "项"),
    "OCR-det": ("文字检测", "块"),
    "OCR-det Predict": ("文字检测", "块"),
    "OCR-rec Predict": ("文字识别", "块"),
}
_REPORT_PROGRESS: ContextVar[Callable[[str, int, int], None] | None] = ContextVar("mineru_progress", default=None)
_tqdm_display = tqdm.display


@wraps(_tqdm_display)
def _display_progress(bar: tqdm, msg: str | None = None, pos: int | None = None) -> bool:
    displayed = _tqdm_display(bar, msg, pos)
    report = _REPORT_PROGRESS.get()
    if displayed and msg is None and report is not None and bar.desc in _STAGES and bar.total:
        report(bar.desc, bar.n, bar.total)
    return displayed


@contextmanager
def track_mineru_progress(task_id: UUID | None) -> Iterator[None]:
    if task_id is None or ingestion_task_store.get(task_id) is None:
        yield
        return

    if tqdm.display is _tqdm_display:
        tqdm.display = _display_progress
    ingestion_task_store.update(task_id, stage_detail="正在解析文档")

    def report_progress(stage: str, completed: int, total: int) -> None:
        label, unit = _STAGES[stage]
        ingestion_task_store.update(task_id, stage_detail=f"{label} {completed}/{total} {unit}")

    token = _REPORT_PROGRESS.set(report_progress)
    try:
        yield
    finally:
        _REPORT_PROGRESS.reset(token)
