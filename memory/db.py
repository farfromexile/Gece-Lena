"""SQLite (WAL modu) veritabanı bağlantı ve şema yöneticisi."""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now_iso() -> str:
    """Saat dilimi bilgisi içeren UTC ISO-8601 zaman damgası üretir."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class GeceLenaDB:
    """Gece Lena için thread-safe SQLite (WAL) ve FTS5 veritabanı katmanı."""

    def __init__(self, db_path: str | Path = "memory/data/gece_lena.db") -> None:
        self._is_memory = str(db_path) == ":memory:"
        self.db_path = Path(":memory:") if self._is_memory else Path(db_path)
        self._lock = threading.RLock()
        self.fts_enabled = False

        if not self._is_memory:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        target = ":memory:" if self._is_memory else str(self.db_path)
        self._conn = sqlite3.connect(
            target,
            check_same_thread=False,
            timeout=15.0,
        )
        self._conn.row_factory = sqlite3.Row
        self._configure_connection()
        self._init_schema()

    def _configure_connection(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON;")
            self._conn.execute("PRAGMA busy_timeout = 5000;")
            if not self._is_memory:
                self._conn.execute("PRAGMA journal_mode = WAL;")
                self._conn.execute("PRAGMA synchronous = NORMAL;")

    def _init_schema(self) -> None:
        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS active_facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    valid_from TEXT NOT NULL,
                    valid_to TEXT,
                    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'superseded')),
                    source TEXT NOT NULL DEFAULT 'user',
                    confidence REAL NOT NULL DEFAULT 1.0,
                    reason TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_active_facts_lookup
                    ON active_facts (subject, key, status);

                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    amount REAL NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'TRY',
                    merchant TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'genel',
                    note TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'text',
                    receipt_path TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_expenses_date_cat
                    ON expenses (date, category, currency);

                CREATE TABLE IF NOT EXISTS heart_rates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    bpm INTEGER NOT NULL,
                    source_device TEXT NOT NULL DEFAULT 'watch8_classic',
                    recorded_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_heart_rates_recorded
                    ON heart_rates (recorded_at DESC);

                CREATE TABLE IF NOT EXISTS research_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'queued',
                    summary TEXT NOT NULL DEFAULT '',
                    content TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_research_reports_status
                    ON research_reports (status, created_at DESC);

                CREATE TABLE IF NOT EXISTS notes_index (
                    path TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    modified_at TEXT NOT NULL,
                    indexed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS command_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    command TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_command_logs_created
                    ON command_logs (created_at DESC);

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    actions_json TEXT NOT NULL DEFAULT '[]',
                    source TEXT NOT NULL DEFAULT 'app',
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_chat_messages_created
                    ON chat_messages (created_at DESC);
                """
            )
            try:
                conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
                        path UNINDEXED,
                        title,
                        content,
                        tokenize='unicode61 remove_diacritics 2'
                    );
                    """
                )
                self.fts_enabled = True
            except sqlite3.OperationalError:
                self.fts_enabled = False

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Thread-safe ve otomatik commit/rollback yapan veritabanı bağlamı."""
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    @staticmethod
    def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
        return dict(row) if row is not None else None

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "GeceLenaDB":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Heart rate (Galaxy Watch8 Classic) CRUD yardımcıları
    # ------------------------------------------------------------------

    def add_heart_rate(
        self,
        bpm: int,
        source_device: str = "watch8_classic",
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        bpm_val = int(bpm)
        if bpm_val <= 0 or bpm_val > 300:
            raise ValueError("Geçersiz nabız değeri (1-300 arası olmalı).")
        ts = recorded_at or utc_now_iso()
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO heart_rates (bpm, source_device, recorded_at)
                VALUES (?, ?, ?)
                """,
                (bpm_val, str(source_device).strip() or "watch8_classic", ts),
            )
            row = conn.execute(
                "SELECT * FROM heart_rates WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
        return dict(row)

    def get_latest_heart_rate(self) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM heart_rates ORDER BY recorded_at DESC, id DESC LIMIT 1"
            ).fetchone()
        return self._row_to_dict(row)

    def list_heart_rates(self, limit: int = 60) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 1000))
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM heart_rates ORDER BY recorded_at DESC, id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Research reports CRUD yardımcıları
    # ------------------------------------------------------------------

    def create_research_report(
        self,
        topic: str,
        status: str = "queued",
        summary: str = "",
        content: str = "",
        created_at: str | None = None,
    ) -> dict[str, Any]:
        clean_topic = str(topic).strip()
        if not clean_topic:
            raise ValueError("Araştırma konusu boş olamaz.")
        now = created_at or utc_now_iso()
        completed_at = now if status == "completed" else None
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO research_reports (topic, status, summary, content, created_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (clean_topic, str(status).strip() or "queued", summary, content, now, completed_at),
            )
            row = conn.execute(
                "SELECT * FROM research_reports WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
        return dict(row)

    def update_research_report(
        self,
        report_id: int,
        *,
        status: str | None = None,
        summary: str | None = None,
        content: str | None = None,
        completed_at: str | None = None,
    ) -> dict[str, Any] | None:
        fields: list[str] = []
        params: list[Any] = []
        if status is not None:
            fields.append("status = ?")
            params.append(status)
            if status in {"completed", "failed"} and completed_at is None:
                completed_at = utc_now_iso()
        if summary is not None:
            fields.append("summary = ?")
            params.append(summary)
        if content is not None:
            fields.append("content = ?")
            params.append(content)
        if completed_at is not None:
            fields.append("completed_at = ?")
            params.append(completed_at)

        with self.connection() as conn:
            if fields:
                params.append(int(report_id))
                conn.execute(
                    f"UPDATE research_reports SET {', '.join(fields)} WHERE id = ?",
                    params,
                )
            row = conn.execute(
                "SELECT * FROM research_reports WHERE id = ?",
                (int(report_id),),
            ).fetchone()
        return self._row_to_dict(row)

    def get_research_report(self, report_id: int) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM research_reports WHERE id = ?",
                (int(report_id),),
            ).fetchone()
        return self._row_to_dict(row)

    def list_research_reports(
        self,
        limit: int = 50,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 500))
        with self.connection() as conn:
            if status:
                rows = conn.execute(
                    """
                    SELECT * FROM research_reports
                    WHERE status = ?
                    ORDER BY created_at DESC, id DESC
                    LIMIT ?
                    """,
                    (status, safe_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM research_reports
                    ORDER BY created_at DESC, id DESC
                    LIMIT ?
                    """,
                    (safe_limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    def delete_research_report(self, report_id: int) -> bool:
        with self.connection() as conn:
            cur = conn.execute(
                "DELETE FROM research_reports WHERE id = ?",
                (int(report_id),),
            )
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Command logs CRUD yardımcıları
    # ------------------------------------------------------------------

    def log_command(
        self,
        source: str,
        command: str,
        result: Any,
    ) -> dict[str, Any]:
        payload = (
            result
            if isinstance(result, str)
            else json.dumps(result, ensure_ascii=False, default=str)
        )
        now = utc_now_iso()
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO command_logs (source, command, result_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (str(source).strip() or "unknown", str(command), payload, now),
            )
            row = conn.execute(
                "SELECT * FROM command_logs WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
        return dict(row)

    def list_command_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 500))
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM command_logs ORDER BY id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Chat messages (Gece Lena sohbet geçmişi) CRUD yardımcıları
    # ------------------------------------------------------------------

    @staticmethod
    def _decode_chat_row(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        raw_actions = item.get("actions_json") or "[]"
        try:
            parsed = json.loads(raw_actions)
            item["actions"] = parsed if isinstance(parsed, list) else []
        except (json.JSONDecodeError, TypeError):
            item["actions"] = []
        return item

    def add_chat_message(
        self,
        role: str,
        content: str,
        actions: list[dict[str, Any]] | None = None,
        source: str = "app",
        created_at: str | None = None,
    ) -> dict[str, Any]:
        clean_role = str(role).strip().lower() or "user"
        clean_content = str(content)
        clean_source = str(source).strip() or "app"
        actions_payload = json.dumps(
            actions if isinstance(actions, list) else [],
            ensure_ascii=False,
            default=str,
        )
        ts = created_at or utc_now_iso()
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO chat_messages (role, content, actions_json, source, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_role, clean_content, actions_payload, clean_source, ts),
            )
            row = conn.execute(
                "SELECT * FROM chat_messages WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
        return self._decode_chat_row(row)

    def list_chat_messages(self, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 500))
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM chat_messages
                    ORDER BY id DESC
                    LIMIT ?
                )
                ORDER BY id ASC
                """,
                (safe_limit,),
            ).fetchall()
        return [self._decode_chat_row(r) for r in rows]
