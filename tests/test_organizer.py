"""Testes de movimentação segura, colisão de nomes, Dry-Run e Desfazer."""

from pathlib import Path

from autocraft.config import AppConfig
from autocraft.db import HistoryStore
from autocraft.organizer import process_file, scan_folder, undo_move


def test_move_and_undo(tmp_path: Path) -> None:
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    installer = downloads / "app_setup.exe"
    installer.write_bytes(b"binary")

    cfg = AppConfig(watched_folders=[str(downloads)], dry_run=False)
    store = HistoryStore(tmp_path / "history.db")

    rec = process_file(installer, cfg, store)
    assert rec is not None
    assert rec.status == "moved"
    assert rec.category == "Instaladores"
    assert not installer.exists()
    assert Path(rec.dest_path).exists()

    undone = undo_move(rec.id, store)
    assert undone.status == "undone"
    assert installer.exists()
    assert not Path(rec.dest_path).exists()


def test_collision_creates_unique_name(tmp_path: Path) -> None:
    downloads = tmp_path / "Downloads"
    (downloads / "Compactados").mkdir(parents=True)
    (downloads / "Compactados" / "arquivo.zip").write_bytes(b"old")
    new_zip = downloads / "arquivo.zip"
    new_zip.write_bytes(b"new")

    cfg = AppConfig(watched_folders=[str(downloads)])
    store = HistoryStore(tmp_path / "history.db")

    rec = process_file(new_zip, cfg, store)
    assert rec is not None
    assert Path(rec.dest_path).name == "arquivo (1).zip"
    assert Path(rec.dest_path).read_bytes() == b"new"


def test_dry_run_does_not_move_files(tmp_path: Path) -> None:
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    img = downloads / "foto.png"
    img.write_bytes(b"png")

    cfg = AppConfig(watched_folders=[str(downloads)], dry_run=True)
    store = HistoryStore(tmp_path / "history.db")

    records = scan_folder(downloads, cfg, store)
    assert len(records) == 1
    assert records[0].status == "dry_run"
    assert img.exists()
