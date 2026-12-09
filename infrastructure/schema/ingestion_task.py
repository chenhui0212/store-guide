from dataclasses import dataclass
from typing import Literal
from uuid import UUID


IngestionStatus = Literal["queued", "running", "succeeded", "failed"]


@dataclass(frozen=True, slots=True)
class IngestionTask:
    task_id: UUID
    status: IngestionStatus = "queued"
    stage: str | None = None
    stage_detail: str | None = None
    completed_nodes: tuple[tuple[str, float], ...] = ()
    failure: tuple[str, str] | None = None
