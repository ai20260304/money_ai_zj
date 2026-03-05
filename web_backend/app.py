from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from core.categories import CATEGORY_LABELS
from .service import HotspotService


class AppConfigBody(BaseModel):
    schedule_times: list[str]
    categories_enabled: list[str]
    manual_category: str
    output_dir: str
    prompt_template: str
    model: dict[str, Any]
    fetch: dict[str, Any]
    image: dict[str, Any]


def create_app(workspace: Path | None = None) -> FastAPI:
    app = FastAPI(title="Universal Hotspot Web API", version="1.1.0")
    root = workspace or Path.cwd()
    service = HotspotService(root)
    app.state.service = service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/config")
    def get_config() -> dict[str, Any]:
        return service.get_config()

    @app.get("/api/categories")
    def categories() -> dict[str, Any]:
        return {
            "items": [
                {"value": key, "label": label}
                for key, label in CATEGORY_LABELS.items()
            ]
        }

    @app.put("/api/config")
    def put_config(body: AppConfigBody) -> dict[str, Any]:
        try:
            return service.update_config(body.model_dump())
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/run-now")
    def run_now(category: str | None = Query(default=None)) -> dict[str, Any]:
        try:
            return service.run_now(category=category)
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.post("/api/scheduler/start")
    def start_scheduler() -> dict[str, Any]:
        return service.start_scheduler()

    @app.post("/api/scheduler/stop")
    def stop_scheduler() -> dict[str, Any]:
        return service.stop_scheduler()

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        return service.get_status()

    @app.get("/api/logs")
    def logs(limit: int = Query(default=200, ge=1, le=1000)) -> dict[str, Any]:
        return {"items": service.get_logs(limit)}

    @app.get("/api/output/{filename}")
    def output_file(filename: str) -> FileResponse:
        safe_name = Path(filename).name
        file_path = (root / service.config.output_dir / safe_name).resolve()
        output_root = (root / service.config.output_dir).resolve()
        if output_root not in file_path.parents or not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在")
        return FileResponse(file_path)

    return app


app = create_app()
