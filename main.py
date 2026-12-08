from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from api import ingestion, query
from api.exception_handlers import register_exception_handlers
from services.ingestion_service import IngestionService
from services.query_service import QueryService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    service = IngestionService()
    query_service = QueryService()
    app.state.ingestion_service = service
    app.state.query_service = query_service
    try:
        yield
    finally:
        await run_in_threadpool(service.close)


app = FastAPI(title="Store Guide", lifespan=lifespan)

register_exception_handlers(app)

# 添加路由
app.include_router(ingestion.router)
app.include_router(query.router)

# 挂载静态资源
app.mount("/", StaticFiles(directory="static", html=True), name="/")
