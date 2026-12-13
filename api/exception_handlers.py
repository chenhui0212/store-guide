from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from core.exceptions import ServiceError
from schemas.response import ApiResponse


def error_response(code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=200,
        content=ApiResponse(code=code, message=message).model_dump(),
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ServiceError)
    async def handle_service_error(request: Request, e: ServiceError) -> JSONResponse:
        return error_response(e.code, e.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, e: RequestValidationError) -> JSONResponse:
        return error_response("invalid_request", "请求参数无效")

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, e: HTTPException) -> JSONResponse:
        if e.status_code >= 500:
            return await handle_unexpected_error(request, e)
        message = e.detail if isinstance(e.detail, str) else "请求处理失败"
        return error_response("http_error", message)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, e: Exception) -> JSONResponse:
        return error_response("internal_error", "服务器内部错误")
