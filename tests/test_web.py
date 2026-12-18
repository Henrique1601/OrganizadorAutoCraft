"""Testes da API FastAPI e assets de ícone."""

from pathlib import Path
from fastapi.testclient import TestClient

from autocraft.config import AppConfig
from autocraft.db import HistoryStore
from autocraft.watcher import FolderWatcherManager
from autocraft.web import create_app


def test_api_scan_history_undo_and_icons(tmp_path: Path) -> None:
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    sample = downloads / "planilha_gastos.xlsx"
    sample.write_bytes(b"xlsx")

    state = {"cfg": AppConfig(watched_folders=[str(downloads)], gemini_api_key="secret-123")}
    store = HistoryStore(tmp_path / "history.db")
    watcher = FolderWatcherManager(get_config=lambda: state["cfg"], store=store)

    app = create_app(
        get_config=lambda: state["cfg"],
        set_config=lambda c: state.__setitem__("cfg", c),
        store=store,
        watcher=watcher,
        config_path=tmp_path / "config.json",
    )
    client = TestClient(app)

    # Ícones e página inicial
    assert client.get("/").status_code == 200
    assert client.get("/favicon.ico").status_code == 200
    assert client.get("/assets/icon.svg").status_code == 200

    # Chave mascarada
    cfg_resp = client.get("/api/config").json()
    assert cfg_resp["gemini_api_key"] == "***"

    # Scan e Undo
    scan_resp = client.post("/api/scan", json={"dry_run": False}).json()
    assert scan_resp["processed"] == 1
    log_id = scan_resp["items"][0]["id"]
    assert not sample.exists()

    undo_resp = client.post(f"/api/undo/{log_id}").json()
    assert undo_resp["record"]["status"] == "undone"
    assert sample.exists()
