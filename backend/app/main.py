"""ChartSense FastAPI application entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import FRONTEND_DIST_DIR, UPLOADS_DIR, get_settings
from app.database import ensure_data_dirs, init_db
from app.routers import analyze, broker, journal, settings


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


ensure_data_dirs()

app = FastAPI(
    title="ChartSense API",
    description="Educational chart analysis and paper-trading plan generator.",
    version="1.0.0",
    lifespan=lifespan,
)

cors_list = [
    origin.strip()
    for origin in get_settings().cors_origins.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

app.include_router(analyze.router)
app.include_router(broker.router)
app.include_router(journal.router)
app.include_router(settings.router)


@app.get("/api/health")
def health_check() -> dict:
    return {"status": "ok", "service": "ChartSense"}


assets_dir = FRONTEND_DIST_DIR / "assets"
if assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa(full_path: str):
    if full_path.startswith("api/") or full_path == "api" or full_path.startswith("uploads/"):
        raise HTTPException(status_code=404, detail="Not found")

    dist_root = FRONTEND_DIST_DIR.resolve()
    index_file = dist_root / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=404, detail="Frontend build not found")

    if full_path:
        candidate = (dist_root / full_path).resolve()
        if candidate.is_relative_to(dist_root) and candidate.is_file():
            return FileResponse(candidate)

    return FileResponse(index_file)
