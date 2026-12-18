"""Movimentação segura de arquivos, prevenção de sobrescrita, Dry-Run e Desfazer."""

from __future__ import annotations

import shutil
from pathlib import Path

from autocraft.classifier import classify_file
from autocraft.config import AppConfig
from autocraft.db import HistoryStore, MoveRecord


def should_ignore(file_path: Path, cfg: AppConfig) -> bool:
    """Verifica se o arquivo deve ser ignorado (temporários, ocultos, pastas)."""
    if not file_path.exists() or not file_path.is_file():
        return True
    name = file_path.name
    if name.startswith(".") or name.startswith("~$"):
        return True
    ext = file_path.suffix.lower()
    if ext in [e.lower() for e in cfg.ignore_extensions]:
        return True
    if name.lower() in {"desktop.ini", "thumbs.db"}:
        return True
    return False


def unique_dest_path(target_dir: Path, filename: str) -> Path:
    """Gera caminho único evitando sobrescrever arquivos existentes."""
    candidate = target_dir / filename
    if not candidate.exists():
        return candidate
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 1
    while True:
        candidate = target_dir / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def process_file(
    file_path: Path,
    cfg: AppConfig,
    store: HistoryStore,
    force_dry_run: bool | None = None,
) -> MoveRecord | None:
    """Classifica e move (ou simula) um único arquivo."""
    if should_ignore(file_path, cfg):
        return None

    is_dry_run = cfg.dry_run if force_dry_run is None else force_dry_run
    result = classify_file(file_path, cfg)
    dest_dir = file_path.parent / result.category
    dest_path = unique_dest_path(dest_dir, file_path.name)

    if is_dry_run:
        return store.add_log(
            filename=file_path.name,
            source_path=str(file_path),
            dest_path=str(dest_path),
            category=result.category,
            reason=result.reason,
            confidence=result.confidence,
            method=result.method,
            status="dry_run",
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(str(file_path), str(dest_path))
    return store.add_log(
        filename=file_path.name,
        source_path=str(file_path),
        dest_path=str(dest_path),
        category=result.category,
        reason=result.reason,
        confidence=result.confidence,
        method=result.method,
        status="moved",
    )


def scan_folder(
    folder_path: Path,
    cfg: AppConfig,
    store: HistoryStore,
    force_dry_run: bool | None = None,
) -> list[MoveRecord]:
    """Organiza todos os arquivos soltos na raiz de uma pasta monitorada."""
    if not folder_path.exists() or not folder_path.is_dir():
        return []
    records: list[MoveRecord] = []
    for item in sorted(folder_path.iterdir()):
        if item.is_file():
            rec = process_file(item, cfg, store, force_dry_run=force_dry_run)
            if rec is not None:
                records.append(rec)
    return records


def undo_move(log_id: int, store: HistoryStore) -> MoveRecord:
    """Desfaz uma movimentação anterior devolvendo o arquivo ao local original."""
    record = store.get_log(log_id)
    if record is None:
        raise ValueError(f"Registro #{log_id} não encontrado.")
    if record.status != "moved":
        raise ValueError(f"Registro #{log_id} não pode ser desfeito (status atual: {record.status}).")

    current_path = Path(record.dest_path)
    if not current_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado em: {current_path}")

    original_path = Path(record.source_path)
    original_path.parent.mkdir(parents=True, exist_ok=True)
    restore_target = unique_dest_path(original_path.parent, original_path.name)
    shutil.move(str(current_path), str(restore_target))

    updated = store.mark_undone(log_id)
    assert updated is not None
    return updated
