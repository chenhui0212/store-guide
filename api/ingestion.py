from uuid import UUID

from fastapi import APIRouter, UploadFile

from api.dependencies import IngestionServiceDep
from schemas.ingestion import IngestionGraph, IngestionTaskCreated, IngestionTaskStatus
from schemas.response import ApiResponse

router = APIRouter(prefix="/api/v1/ingestion")


@router.post("/tasks", response_model=IngestionTaskCreated)
def create_ingestion_task(file: UploadFile, service: IngestionServiceDep) -> IngestionTaskCreated:
    task_id = service.submit(file.file, file.filename or "")
    return IngestionTaskCreated(task_id=task_id)


@router.get("/tasks/{task_id}", response_model=IngestionTaskStatus)
def get_ingestion_task(task_id: UUID, service: IngestionServiceDep) -> IngestionTaskStatus:
    return service.get(task_id)


@router.post("/tasks/{task_id}/cancel", response_model=ApiResponse)
def cancel_ingestion_task(task_id: UUID, service: IngestionServiceDep) -> ApiResponse:
    service.cancel(task_id)
    return ApiResponse(message="已取消导入任务")


@router.get("/graph", response_model=IngestionGraph)
def get_ingestion_graph(service: IngestionServiceDep) -> IngestionGraph:
    return service.get_graph()
