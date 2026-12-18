"""Ponto de entrada do OrganizadorAutoCraft (Tray Icon + Painel Web + Watcher)."""

from __future__ import annotations

import argparse
import threading
import webbrowser
import uvicorn

from autocraft.config import AppConfig, load_config
from autocraft.db import HistoryStore
from autocraft.watcher import FolderWatcherManager
from autocraft.web import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="OrganizadorAutoCraft")
    parser.add_argument("--no-tray", action="store_true", help="Executa apenas o servidor web + watcher sem Tray Icon")
    parser.add_argument("--no-browser", action="store_true", help="Não abre o navegador automaticamente ao iniciar")
    parser.add_argument("--port", type=int, default=None, help="Porta do painel web local")
    args = parser.parse_args()

    state = {"config": load_config()}
    if args.port is not None:
        state["config"].port = args.port

    def get_config() -> AppConfig:
        return state["config"]

    def set_config(new_cfg: AppConfig) -> None:
        state["config"] = new_cfg

    store = HistoryStore()
    watcher = FolderWatcherManager(get_config=get_config, store=store)
    app = create_app(get_config=get_config, set_config=set_config, store=store, watcher=watcher)

    watcher.start()
    port = state["config"].port
    uv_config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(uv_config)

    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()

    if args.no_tray:
        try:
            server.run()
        finally:
            watcher.stop()
        return

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    from autocraft.tray import run_tray

    def on_quit() -> None:
        watcher.stop()
        server.should_exit = True

    print(f"OrganizadorAutoCraft rodando em http://127.0.0.1:{port} (ícone na bandeja ativo)")
    run_tray(
        get_config=get_config,
        set_config=set_config,
        store=store,
        watcher=watcher,
        on_quit=on_quit,
    )


if __name__ == "__main__":
    main()
