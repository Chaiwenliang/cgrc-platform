from contextlib import asynccontextmanager

from fastapi import FastAPI

from cgrc.admin_ui import mount_admin_ui
from cgrc.api.admin_ops import router as admin_ops_router
from cgrc.api.assistant import router as assistant_router
from cgrc.api.model_config import router as model_config_router
from cgrc.api.admin_platform import router as admin_platform_router
from cgrc.api.appeal import router as appeal_router
from cgrc.api.dashboard import router as dashboard_router
from cgrc.api.ingest import router as ingest_router
from cgrc.api.metrics import router as metrics_router
from cgrc.api.query import router as query_router
from cgrc.api.register import router as register_router
from cgrc.api.review import router as review_router
from cgrc.api.standards import router as standards_router
from cgrc.api.strategy import router as strategy_router
from cgrc.api.user import router as user_router
from cgrc.api.webhook import router as webhook_router
from cgrc.core.config import StorageBackend, get_settings
from cgrc.db.session import close_db, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    if get_settings().storage.backend == StorageBackend.DATABASE:
        await init_db()
    yield
    if get_settings().storage.backend == StorageBackend.DATABASE:
        await close_db()


app = FastAPI(title="CGRC Platform", version="0.1.0", lifespan=lifespan)
app.include_router(ingest_router, prefix="/v1", tags=["ingest"])
app.include_router(query_router, prefix="/v1", tags=["query"])
app.include_router(metrics_router, prefix="/v1", tags=["metrics"])
app.include_router(register_router, prefix="/v1", tags=["register"])
app.include_router(review_router, prefix="/v1", tags=["review"])
app.include_router(appeal_router, prefix="/v1", tags=["appeal"])
app.include_router(user_router, prefix="/v1", tags=["user"])
app.include_router(webhook_router, prefix="/v1", tags=["webhook"])
app.include_router(strategy_router, prefix="/v1", tags=["strategy"])
app.include_router(standards_router, prefix="/v1", tags=["standards"])
app.include_router(dashboard_router, prefix="/v1", tags=["dashboard"])
app.include_router(admin_platform_router, prefix="/v1", tags=["admin"])
app.include_router(admin_ops_router, prefix="/v1", tags=["admin"])
app.include_router(assistant_router, prefix="/v1", tags=["assistant"])
app.include_router(model_config_router, prefix="/v1", tags=["model-config"])
mount_admin_ui(app)


@app.get("/health")
async def health():
    settings = get_settings()
    payload: dict[str, object] = {
        "status": "ok",
        "environment": settings.environment,
        "storage_backend": settings.storage.backend.value,
    }
    if settings.storage.backend == StorageBackend.DATABASE:
        from cgrc.db.migrate import list_missing_schema_columns_sync
        from cgrc.db.session import ensure_schema_patches, get_engine

        await ensure_schema_patches()
        async with get_engine().connect() as conn:
            missing = await conn.run_sync(list_missing_schema_columns_sync)
        payload["schema_ok"] = len(missing) == 0
        if missing:
            payload["schema_missing"] = [f"{t}.{c}" for t, c in missing]
            payload["status"] = "degraded"
    return payload
