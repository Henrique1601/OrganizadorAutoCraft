"""Ícone de bandeja do sistema (Windows System Tray) com pystray."""

from __future__ import annotations

import sys
import webbrowser
from pathlib import Path
from typing import Callable

from PIL import Image
import pystray

from autocraft.config import AppConfig, save_config
from autocraft.db import HistoryStore
from autocraft.organizer import scan_folder
from autocraft.watcher import FolderWatcherManager

_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
ICON_PATH = _ROOT / "autocraft" / "assets" / "icon.png"


def run_tray(
    *,
    get_config: Callable[[], AppConfig],
    set_config: Callable[[AppConfig], None],
    store: HistoryStore,
    watcher: FolderWatcherManager,
    on_quit: Callable[[], None],
    config_path: Path | None = None,
) -> None:
    """Inicia o ícone na bandeja do Windows (bloqueia até clicar em Sair)."""
    image = Image.open(ICON_PATH)

    def open_dashboard(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        cfg = get_config()
        webbrowser.open(f"http://127.0.0.1:{cfg.port}")

    def run_scan_now(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        cfg = get_config()
        for folder in cfg.watched_folders:
            scan_folder(Path(folder), cfg, store)

    def toggle_watch(icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        cfg = get_config().model_copy(deep=True)
        cfg.auto_watch = not cfg.auto_watch
        save_config(cfg, config_path)
        set_config(cfg)
        watcher.restart()
        icon.update_menu()

    def quit_app(icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        icon.stop()
        on_quit()

    def watch_label(_item: pystray.MenuItem) -> str:
        return "Pausar Monitoramento" if get_config().auto_watch else "Retomar Monitoramento"

    menu = pystray.Menu(
        pystray.MenuItem("Abrir Painel Web", open_dashboard, default=True),
        pystray.MenuItem("Organizar Agora", run_scan_now),
        pystray.MenuItem(watch_label, toggle_watch),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Sair", quit_app),
    )

    tray = pystray.Icon("OrganizadorAutoCraft", image, "OrganizadorAutoCraft", menu)
    tray.run()
