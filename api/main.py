from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from api import ingestion
from api.exception_handlers import register_exception_handlers
from services.ingestion_service import IngestionService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    service = IngestionService()
    app.state.ingestion_service = service
    try:
        yield
    finally:
        await run_in_threadpool(service.close)


app = FastAPI(title="Store Guide", lifespan=lifespan)
register_exception_handlers(app)
app.include_router(ingestion.router)
