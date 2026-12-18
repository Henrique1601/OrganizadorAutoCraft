"""Painel Web Local e API REST do OrganizadorAutoCraft."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from autocraft.config import AppConfig, ClassificationRule, save_config
from autocraft.db import HistoryStore
from autocraft.organizer import scan_folder, undo_move
from autocraft.watcher import FolderWatcherManager

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
STATIC_DIR = BASE_DIR / "static"
ASSETS_DIR = BASE_DIR / "autocraft" / "assets"


class ScanRequest(BaseModel):
    dry_run: bool | None = None


class ConfigUpdateRequest(BaseModel):
    watched_folders: list[str]
    rules: list[ClassificationRule]
    dry_run: bool
    auto_watch: bool
    ai_enabled: bool
    gemini_model: str = "gemini-2.5-flash"
    gemini_api_key: str | None = None


def create_app(
    *,
    get_config: Callable[[], AppConfig],
    set_config: Callable[[AppConfig], None],
    store: HistoryStore,
    watcher: FolderWatcherManager,
    config_path: Path | None = None,
) -> FastAPI:
    """Cria a instância FastAPI conectada ao watcher e histórico."""
    app = FastAPI(title="OrganizadorAutoCraft", version="1.0.0")

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    if ASSETS_DIR.exists():
        app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

    @app.get("/", response_class=HTMLResponse)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/favicon.ico")
    def favicon() -> FileResponse:
        return FileResponse(ASSETS_DIR / "favicon.ico")

    @app.get("/api/status")
    def status() -> dict:
        cfg = get_config()
        return {
            "watcher_running": watcher.is_running,
            "active_folders": watcher.active_folders,
            "watched_folders": cfg.watched_folders,
            "dry_run": cfg.dry_run,
            "auto_watch": cfg.auto_watch,
            "ai_enabled": cfg.ai_enabled,
            "has_api_key": bool(cfg.effective_api_key()),
            "stats": store.stats(),
        }

    @app.get("/api/history")
    def history(limit: int = 100) -> dict:
        records = store.list_logs(limit=limit)
        return {"items": [r.model_dump() for r in records]}

    @app.post("/api/undo/{log_id}")
    def undo(log_id: int) -> dict:
        try:
            updated = undo_move(log_id, store)
            return {"ok": True, "record": updated.model_dump()}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/scan")
    def scan(req: ScanRequest | None = None) -> dict:
        cfg = get_config()
        dry_run = req.dry_run if req is not None else None
        all_records = []
        for folder in cfg.watched_folders:
            all_records.extend(scan_folder(Path(folder), cfg, store, force_dry_run=dry_run))
        return {
            "ok": True,
            "processed": len(all_records),
            "items": [r.model_dump() for r in all_records],
        }

    @app.get("/api/config")
    def get_cfg() -> dict:
        cfg = get_config()
        data = cfg.model_dump()
        data["gemini_api_key"] = "***" if cfg.gemini_api_key else ""
        data["has_env_api_key"] = bool(cfg.effective_api_key())
        return data

    @app.put("/api/config")
    def update_cfg(req: ConfigUpdateRequest) -> dict:
        current = get_config()
        new_key = current.gemini_api_key
        if req.gemini_api_key is not None and req.gemini_api_key != "***":
            new_key = req.gemini_api_key.strip()

        updated = AppConfig(
            watched_folders=[f.strip() for f in req.watched_folders if f.strip()],
            rules=req.rules,
            dry_run=req.dry_run,
            auto_watch=req.auto_watch,
            ai_enabled=req.ai_enabled,
            gemini_model=req.gemini_model.strip() or "gemini-2.5-flash",
            gemini_api_key=new_key,
            ignore_extensions=current.ignore_extensions,
            port=current.port,
        )
        save_config(updated, config_path)
        set_config(updated)
        watcher.restart()
        return {"ok": True}

    return app
