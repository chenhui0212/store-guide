from uuid import UUID

from fastapi import APIRouter, Request, UploadFile

from schema.ingestion import IngestionGraph, IngestionTaskCreated, IngestionTaskStatus
from schema.response import ApiResponse
from services.ingestion_service import IngestionService

router = APIRouter(prefix="/api/v1/ingestion")


@router.post("/tasks", response_model=IngestionTaskCreated)
def create_ingestion_task(file: UploadFile, request: Request) -> IngestionTaskCreated:
    service: IngestionService = request.app.state.ingestion_service
    task_id = service.submit(file.file, file.filename or "")
    return IngestionTaskCreated(task_id=task_id)


@router.get("/tasks/{task_id}", response_model=IngestionTaskStatus)
def get_ingestion_task(task_id: UUID, request: Request) -> IngestionTaskStatus:
    service: IngestionService = request.app.state.ingestion_service
    return service.get(task_id)


@router.post("/tasks/{task_id}/cancel", response_model=ApiResponse)
def cancel_ingestion_task(task_id: UUID, request: Request) -> ApiResponse:
    service: IngestionService = request.app.state.ingestion_service
    service.cancel(task_id)
    return ApiResponse(message="已取消导入任务")


@router.get("/graph", response_model=IngestionGraph)
def get_ingestion_graph(request: Request) -> IngestionGraph:
    service: IngestionService = request.app.state.ingestion_service
    return service.get_graph()
