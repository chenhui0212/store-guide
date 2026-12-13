"""HTTP 请求中的用户身份和应用服务。"""
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, Request, Response

from services.ingestion_service import IngestionService
from services.query_service import QueryService

_USER_COOKIE = "store_guide_chat_owner"


def _chat_user_id(request: Request, response: Response) -> UUID:
    response.headers["Cache-Control"] = "no-store"
    try:
        return UUID(request.cookies.get(_USER_COOKIE, ""))
    except ValueError:
        user_id = uuid4()
        response.set_cookie(
            _USER_COOKIE,
            str(user_id),
            max_age=365 * 24 * 60 * 60,
            path="/api/v1/query",
            secure=request.url.scheme == "https",
            httponly=True,
            samesite="lax",
        )
        return user_id


def _ingestion_service(request: Request) -> IngestionService:
    return request.app.state.ingestion_service


def _query_service(request: Request) -> QueryService:
    return request.app.state.query_service


ChatUserId = Annotated[UUID, Depends(_chat_user_id)]
IngestionServiceDep = Annotated[IngestionService, Depends(_ingestion_service)]
QueryServiceDep = Annotated[QueryService, Depends(_query_service)]
