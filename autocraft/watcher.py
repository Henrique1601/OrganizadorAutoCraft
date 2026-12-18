"""Monitoramento em tempo real das pastas configuradas com Watchdog."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable
from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from autocraft.config import AppConfig
from autocraft.db import HistoryStore, MoveRecord
from autocraft.organizer import process_file, should_ignore


class _FolderEventHandler(FileSystemEventHandler):
    """Captura criação e renomeação de arquivos na raiz da pasta monitorada."""

    def __init__(
        self,
        watched_root: Path,
        get_config: Callable[[], AppConfig],
        store: HistoryStore,
        on_processed: Callable[[MoveRecord], None] | None = None,
    ) -> None:
        super().__init__()
        self.watched_root = watched_root.resolve()
        self.get_config = get_config
        self.store = store
        self.on_processed = on_processed
        self._pending: set[Path] = set()
        self._lock = threading.Lock()

    def on_created(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._schedule(Path(str(event.src_path)))

    def on_moved(self, event: FileSystemEvent) -> None:
        if not event.is_directory and hasattr(event, "dest_path"):
            self._schedule(Path(str(event.dest_path)))

    def _schedule(self, file_path: Path) -> None:
        # Só organiza arquivos diretamente na raiz da pasta monitorada (evita loop nas subpastas)
        try:
            if file_path.parent.resolve() != self.watched_root:
                return
        except OSError:
            return

        with self._lock:
            if file_path in self._pending:
                return
            self._pending.add(file_path)

        thread = threading.Thread(target=self._process_after_settle, args=(file_path,), daemon=True)
        thread.start()

    def _process_after_settle(self, file_path: Path) -> None:
        try:
            # Aguarda estabilização do arquivo (downloads em andamento)
            if not _wait_until_stable(file_path):
                return
            cfg = self.get_config()
            if not cfg.auto_watch or should_ignore(file_path, cfg):
                return
            record = process_file(file_path, cfg, self.store)
            if record and self.on_processed:
                self.on_processed(record)
        finally:
            with self._lock:
                self._pending.discard(file_path)


def _wait_until_stable(file_path: Path, checks: int = 3, interval: float = 0.4) -> bool:
    last_size = -1
    for _ in range(checks):
        if not file_path.exists():
            return False
        try:
            size = file_path.stat().st_size
        except OSError:
            return False
        if size == last_size and size >= 0:
            return True
        last_size = size
        time.sleep(interval)
    return file_path.exists()


class FolderWatcherManager:
    """Gerencia o ciclo de vida do Observer do Watchdog."""

    def __init__(
        self,
        get_config: Callable[[], AppConfig],
        store: HistoryStore,
        on_processed: Callable[[MoveRecord], None] | None = None,
    ) -> None:
        self.get_config = get_config
        self.store = store
        self.on_processed = on_processed
        self._observer: Observer | None = None
        self._lock = threading.Lock()
        self.active_folders: list[str] = []

    @property
    def is_running(self) -> bool:
        return self._observer is not None and self._observer.is_alive()

    def start(self) -> None:
        with self._lock:
            self._stop_unlocked()
            cfg = self.get_config()
            if not cfg.auto_watch:
                self.active_folders = []
                return

            observer = Observer()
            watched: list[str] = []
            for folder_str in cfg.watched_folders:
                folder = Path(folder_str)
                if folder.exists() and folder.is_dir():
                    handler = _FolderEventHandler(
                        folder, self.get_config, self.store, self.on_processed
                    )
                    observer.schedule(handler, str(folder), recursive=False)
                    watched.append(str(folder))

            if watched:
                observer.start()
                self._observer = observer
            self.active_folders = watched

    def stop(self) -> None:
        with self._lock:
            self._stop_unlocked()

    def restart(self) -> None:
        self.start()

    def _stop_unlocked(self) -> None:
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=3)
            self._observer = None
        self.active_folders = []
