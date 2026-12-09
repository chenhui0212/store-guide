from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from infrastructure.schema.ingestion_task import IngestionStatus
from schema.response import ApiResponse


class IngestionTaskCreated(ApiResponse):
    task_id: UUID
    status: Literal["queued"] = "queued"


class CompletedIngestionNode(BaseModel):
    name: str
    duration_seconds: float


class IngestionTaskStatus(ApiResponse):
    task_id: UUID
    status: IngestionStatus
    stage: str | None = None
    stage_detail: str | None = None
    completed_nodes: list[CompletedIngestionNode] = Field(default_factory=list)
    total_execution_seconds: float = 0.0


class IngestionGraphNode(BaseModel):
    id: str
    label: str


class IngestionGraphEdge(BaseModel):
    source: str
    target: str


class IngestionGraph(ApiResponse):
    nodes: list[IngestionGraphNode]
    edges: list[IngestionGraphEdge]
