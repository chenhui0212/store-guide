from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from api import ingestion, query
from api.exception_handlers import register_exception_handlers
from core.logging import setup_logging
from services.ingestion_service import IngestionService
from services.query_service import QueryService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    setup_logging()
    ingestion_service = IngestionService()
    app.state.ingestion_service = ingestion_service
    try:
        app.state.query_service = QueryService()
        yield
    finally:
        await run_in_threadpool(ingestion_service.close)


app = FastAPI(title="Store Guide", lifespan=lifespan)

register_exception_handlers(app)

# 添加路由
app.include_router(ingestion.router)
app.include_router(query.router)

# 挂载静态资源
app.mount("/", StaticFiles(directory="static", html=True), name="/")
