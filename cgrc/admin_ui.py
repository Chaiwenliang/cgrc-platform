from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ADMIN_STATIC_DIR = Path(__file__).resolve().parent / "static" / "admin"


def mount_admin_ui(app: FastAPI) -> None:
    """Serve built React admin at /admin with SPA fallback (CAP-14)."""
    index = ADMIN_STATIC_DIR / "index.html"
    if not index.is_file():
        return

    assets_dir = ADMIN_STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/admin/assets", StaticFiles(directory=str(assets_dir)), name="admin-assets")

    @app.get("/admin", include_in_schema=False)
    @app.get("/admin/", include_in_schema=False)
    @app.get("/admin/{full_path:path}", include_in_schema=False)
    async def admin_spa(full_path: str = ""):
        if full_path and not full_path.startswith("assets/"):
            candidate = ADMIN_STATIC_DIR / full_path
            if candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(index)
