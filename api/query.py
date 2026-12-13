from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Query, Response

from api.dependencies import ChatUserId, QueryServiceDep
from infrastructure.query_sse import stream_query_status
from schemas.query import AskRequest, QueryTaskAccepted, RenameSessionRequest, SessionList, TurnList
from schemas.response import ApiResponse

router = APIRouter(prefix="/api/v1/query")
PageLimit = Annotated[int, Query(ge=1, le=100)]


@router.post("/turns", response_model=QueryTaskAccepted)
def ask_first_turn(
    body: AskRequest, user_id: ChatUserId, service: QueryServiceDep, background_tasks: BackgroundTasks,
) -> QueryTaskAccepted:
    return service.ask(user_id, None, body.question, background_tasks)


@router.get("/sessions", response_model=SessionList)
def list_sessions(
    user_id: ChatUserId,
    service: QueryServiceDep,
    limit: PageLimit = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SessionList:
    sessions = service.list_sessions(user_id, limit=limit + 1, offset=offset)
    return SessionList(sessions=sessions[:limit], has_more=len(sessions) > limit)


@router.patch("/sessions/{session_id}", response_model=ApiResponse)
def rename_session(
    session_id: UUID, body: RenameSessionRequest, user_id: ChatUserId, service: QueryServiceDep,
) -> ApiResponse:
    service.rename_session(user_id, session_id, body.title)
    return ApiResponse(message="会话已重命名")


@router.delete("/sessions/{session_id}", response_model=ApiResponse)
def delete_session(session_id: UUID, user_id: ChatUserId, service: QueryServiceDep) -> ApiResponse:
    service.delete_session(user_id, session_id)
    return ApiResponse(message="会话已删除")


@router.get("/sessions/{session_id}/turns", response_model=TurnList)
def list_turns(
    session_id: UUID,
    user_id: ChatUserId,
    service: QueryServiceDep,
    limit: PageLimit = 30,
    before_id: Annotated[int | None, Query(ge=1)] = None,
) -> TurnList:
    turns = service.list_turns(user_id, session_id, limit=limit + 1, before_id=before_id)
    return TurnList(
        turns=list(reversed(turns[:limit])),
        next_before_id=turns[limit - 1].id if len(turns) > limit else None,
    )


@router.post("/sessions/{session_id}/turns", response_model=QueryTaskAccepted)
def ask(
    session_id: UUID, body: AskRequest, user_id: ChatUserId, service: QueryServiceDep, background_tasks: BackgroundTasks,
) -> QueryTaskAccepted:
    return service.ask(user_id, session_id, body.question, background_tasks)


@router.get("/tasks/{task_id}", response_class=Response)
async def task_status(task_id: UUID, user_id: ChatUserId) -> Response:
    return stream_query_status(user_id, task_id)
