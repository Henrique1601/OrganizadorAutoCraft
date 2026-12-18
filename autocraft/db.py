"""Persistência SQLite para histórico de movimentações e suporte a Desfazer."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from pydantic import BaseModel

from autocraft.config import default_data_dir


class MoveRecord(BaseModel):
    """Registro de uma movimentação (real, simulada ou desfeita)."""

    id: int
    filename: str
    source_path: str
    dest_path: str
    category: str
    reason: str
    confidence: float
    method: str  # "rule" | "ai"
    status: str  # "moved" | "dry_run" | "undone" | "error"
    created_at: str
    undone_at: str | None = None


class HistoryStore:
    """Gerenciador SQLite para histórico de arquivos organizados."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (default_data_dir() / "history.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS move_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    dest_path TEXT NOT NULL,
                    category TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    method TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    undone_at TEXT
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_move_logs_created ON move_logs(created_at DESC)"
            )

    def add_log(
        self,
        *,
        filename: str,
        source_path: str,
        dest_path: str,
        category: str,
        reason: str,
        confidence: float,
        method: str,
        status: str,
    ) -> MoveRecord:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO move_logs
                (filename, source_path, dest_path, category, reason, confidence, method, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (filename, source_path, dest_path, category, reason, confidence, method, status, now),
            )
            row_id = cur.lastrowid
            row = conn.execute("SELECT * FROM move_logs WHERE id = ?", (row_id,)).fetchone()
        return MoveRecord.model_validate(dict(row))

    def list_logs(self, limit: int = 100) -> list[MoveRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM move_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [MoveRecord.model_validate(dict(r)) for r in rows]

    def get_log(self, log_id: int) -> MoveRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM move_logs WHERE id = ?", (log_id,)).fetchone()
        return MoveRecord.model_validate(dict(row)) if row else None

    def mark_undone(self, log_id: int) -> MoveRecord | None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE move_logs SET status = 'undone', undone_at = ? WHERE id = ?",
                (now, log_id),
            )
            row = conn.execute("SELECT * FROM move_logs WHERE id = ?", (log_id,)).fetchone()
        return MoveRecord.model_validate(dict(row)) if row else None

    def stats(self) -> dict[str, int]:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM move_logs").fetchone()[0]
            moved = conn.execute(
                "SELECT COUNT(*) FROM move_logs WHERE status = 'moved'"
            ).fetchone()[0]
            dry_run = conn.execute(
                "SELECT COUNT(*) FROM move_logs WHERE status = 'dry_run'"
            ).fetchone()[0]
            undone = conn.execute(
                "SELECT COUNT(*) FROM move_logs WHERE status = 'undone'"
            ).fetchone()[0]
        return {"total": total, "moved": moved, "dry_run": dry_run, "undone": undone}
