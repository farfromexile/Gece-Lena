"""Uygulama durumu (AppState) ve modül bağlayıcı adaptörler.

Paralel geliştirilen windows_control, memory ve integrations paketleri eksik olsa
veya opsiyonel bağımlılıkları kurulu olmasa dahi sunucu sorunsuz ayağa kalkar.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Request

from backend.config_loader import AppConfig, get_config
from backend.event_bus import EventBus

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AppState:
    """Tüm servis örneklerini ve SQLite yardımcılarını tutan merkezi durum nesnesi."""

    def __init__(self, config: AppConfig | None = None) -> None:
        self.config: AppConfig = config or get_config()
        self.started_at: float = time.time()
        self.started_at_iso: str = utc_now_iso()
        self.event_bus: EventBus = EventBus(history_size=self.config.command_history_limit)

        self._fallback_db_lock = threading.Lock()
        self.module_status: dict[str, str] = {}

        # Çekirdek bileşenler
        self.db: Any = None
        self.active_facts: Any = None
        self.expense_tracker: Any = None
        self.obsidian_sync: Any = None
        self.project_tracker: Any = None

        # Entegrasyon istemcileri
        self.spotify: Any = None
        self.tuya: Any = None
        self.blog: Any = None
        self.gemini: Any = None
        self.adb: Any = None

        # Orchestrator & Router (main.py / create_app içinde doldurulur)
        self.orchestrator: Any = None
        self.router: Any = None

        self._init_memory()
        self._init_integrations()
        self._check_windows_control()

    # ------------------------------------------------------------------ #
    # Başlatma yardımcıları                                               #
    # ------------------------------------------------------------------ #
    def _ensure_fallback_schema(self) -> None:
        """memory.db modülü yoksa bile temel tabloları güvence altına alır."""
        self.config.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.config.db_path) as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS heart_rates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    bpm INTEGER NOT NULL,
                    source_device TEXT DEFAULT 'watch8-classic',
                    recorded_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS research_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    status TEXT NOT NULL,
                    summary TEXT DEFAULT '',
                    content TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS command_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    command TEXT NOT NULL,
                    result_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _init_memory(self) -> None:
        self.config.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.config.receipts_dir.mkdir(parents=True, exist_ok=True)

        try:
            from memory.db import GeceLenaDB  # type: ignore

            self.db = GeceLenaDB(self.config.db_path)
            self.module_status["memory.db"] = "ready"
        except Exception as exc:
            logger.warning("memory.db yüklenemedi, yerel SQLite fallback aktif: %s", exc)
            self._ensure_fallback_schema()
            self.db = None
            self.module_status["memory.db"] = f"fallback: {exc}"

        if self.db is not None:
            try:
                from memory.active_facts import ActiveFactsStore  # type: ignore

                self.active_facts = ActiveFactsStore(self.db)
                self.module_status["memory.active_facts"] = "ready"
            except Exception as exc:
                logger.warning("memory.active_facts yüklenemedi: %s", exc)
                self.module_status["memory.active_facts"] = f"unavailable: {exc}"

            try:
                from memory.expense_tracker import ExpenseTracker  # type: ignore

                self.expense_tracker = ExpenseTracker(self.db)
                self.module_status["memory.expense_tracker"] = "ready"
            except Exception as exc:
                logger.warning("memory.expense_tracker yüklenemedi: %s", exc)
                self.module_status["memory.expense_tracker"] = f"unavailable: {exc}"

            try:
                from memory.obsidian_sync import ObsidianSync  # type: ignore

                self.obsidian_sync = ObsidianSync(self.db, self.config.obsidian_vault_path)
                self.module_status["memory.obsidian_sync"] = "ready"
            except Exception as exc:
                logger.warning("memory.obsidian_sync yüklenemedi: %s", exc)
                self.module_status["memory.obsidian_sync"] = f"unavailable: {exc}"
        else:
            self.module_status["memory.active_facts"] = "unavailable: db missing"
            self.module_status["memory.expense_tracker"] = "unavailable: db missing"
            self.module_status["memory.obsidian_sync"] = "unavailable: db missing"

        try:
            from memory.project_tracker import ProjectTracker  # type: ignore

            self.project_tracker = ProjectTracker()
            self.module_status["memory.project_tracker"] = "ready"
        except Exception as exc:
            logger.warning("memory.project_tracker yüklenemedi: %s", exc)
            self.module_status["memory.project_tracker"] = f"unavailable: {exc}"

    def _init_integrations(self) -> None:
        try:
            from integrations.spotify_client import SpotifyClient  # type: ignore

            self.spotify = SpotifyClient(
                client_id=self.config.spotify_client_id,
                client_secret=self.config.spotify_client_secret,
                redirect_uri=self.config.spotify_redirect_uri,
                refresh_token=self.config.spotify_refresh_token,
            )
            self.module_status["integrations.spotify"] = (
                "configured" if self._call_is_configured(self.spotify) else "unconfigured"
            )
        except Exception as exc:
            logger.warning("integrations.spotify_client yüklenemedi: %s", exc)
            self.module_status["integrations.spotify"] = f"unavailable: {exc}"

        try:
            from integrations.tuya_light import TuyaLightClient  # type: ignore

            self.tuya = TuyaLightClient(
                device_id=self.config.tuya_device_id,
                ip=self.config.tuya_ip,
                local_key=self.config.tuya_local_key,
                version=self.config.tuya_version,
            )
            self.module_status["integrations.tuya"] = (
                "configured" if self._call_is_configured(self.tuya) else "unconfigured"
            )
        except Exception as exc:
            logger.warning("integrations.tuya_light yüklenemedi: %s", exc)
            self.module_status["integrations.tuya"] = f"unavailable: {exc}"

        try:
            from integrations.exile_blog_mcp import ExileBlogClient  # type: ignore

            self.blog = ExileBlogClient(
                server_url=self.config.exile_blog_url,
                token=self.config.exile_blog_token,
            )
            self.module_status["integrations.exile_blog"] = "ready"
        except Exception as exc:
            logger.warning("integrations.exile_blog_mcp yüklenemedi: %s", exc)
            self.module_status["integrations.exile_blog"] = f"unavailable: {exc}"

        try:
            from integrations.gemini_research import GeminiResearchClient  # type: ignore

            self.gemini = GeminiResearchClient(
                api_key=self.config.gemini_api_key,
                model=self.config.gemini_model,
            )
            self.module_status["integrations.gemini"] = (
                "configured" if self._call_is_configured(self.gemini) else "unconfigured"
            )
        except Exception as exc:
            logger.warning("integrations.gemini_research yüklenemedi: %s", exc)
            self.module_status["integrations.gemini"] = f"unavailable: {exc}"

        try:
            from integrations.adb_phone import AdbPhoneBridge  # type: ignore

            self.adb = AdbPhoneBridge(serial=self.config.adb_serial)
            self.module_status["integrations.adb"] = "ready"
        except Exception as exc:
            logger.warning("integrations.adb_phone yüklenemedi: %s", exc)
            self.module_status["integrations.adb"] = f"unavailable: {exc}"

    def _check_windows_control(self) -> None:
        for mod_name in (
            "windows_control.launcher",
            "windows_control.screenshot",
            "windows_control.system_stats",
            "windows_control.terminal_agent",
        ):
            try:
                __import__(mod_name)
                self.module_status[mod_name] = "ready"
            except Exception as exc:
                self.module_status[mod_name] = f"unavailable: {exc}"

    @staticmethod
    def _call_is_configured(client: Any) -> bool:
        if client is None:
            return False
        attr = getattr(client, "is_configured", None)
        if callable(attr):
            try:
                return bool(attr())
            except Exception:
                return False
        return bool(attr)

    # ------------------------------------------------------------------ #
    # SQLite adaptörleri (memory.db helper varsa onu kullanır)            #
    # ------------------------------------------------------------------ #
    def _connect_sqlite(self) -> sqlite3.Connection:
        self.config.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.config.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def log_command(self, source: str, command: str, result: dict[str, Any]) -> None:
        now = utc_now_iso()
        if self.db is not None:
            for meth_name in ("log_command", "add_command_log"):
                meth = getattr(self.db, meth_name, None)
                if callable(meth):
                    try:
                        meth(source, command, result)
                        return
                    except Exception:
                        break
        serialized = json.dumps(result, ensure_ascii=False, default=str)
        try:
            with self._fallback_db_lock, self._connect_sqlite() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS command_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        source TEXT NOT NULL,
                        command TEXT NOT NULL,
                        result_json TEXT DEFAULT '{}',
                        created_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "INSERT INTO command_logs (source, command, result_json, created_at) VALUES (?, ?, ?, ?)",
                    (source, command, serialized, now),
                )
                conn.commit()
        except Exception as exc:
            logger.debug("Komut günlüğü yazılamadı: %s", exc)

    def record_heart_rate(
        self, bpm: int, source_device: str = "watch8-classic", recorded_at: str | None = None
    ) -> dict[str, Any]:
        ts = recorded_at or utc_now_iso()
        if self.db is not None:
            for meth_name in ("add_heart_rate", "record_heart_rate", "insert_heart_rate"):
                meth = getattr(self.db, meth_name, None)
                if callable(meth):
                    try:
                        res = meth(bpm=bpm, source_device=source_device, recorded_at=ts)
                        if isinstance(res, dict):
                            return res
                        return {
                            "id": res,
                            "bpm": bpm,
                            "source_device": source_device,
                            "recorded_at": ts,
                        }
                    except TypeError:
                        try:
                            res = meth(bpm, source_device, ts)
                            if isinstance(res, dict):
                                return res
                            return {
                                "id": res,
                                "bpm": bpm,
                                "source_device": source_device,
                                "recorded_at": ts,
                            }
                        except Exception:
                            break
                    except Exception:
                        break

        with self._fallback_db_lock, self._connect_sqlite() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS heart_rates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    bpm INTEGER NOT NULL,
                    source_device TEXT DEFAULT 'watch8-classic',
                    recorded_at TEXT NOT NULL
                )
                """
            )
            cur = conn.execute(
                "INSERT INTO heart_rates (bpm, source_device, recorded_at) VALUES (?, ?, ?)",
                (int(bpm), source_device, ts),
            )
            conn.commit()
            row_id = cur.lastrowid
        return {
            "id": row_id,
            "bpm": int(bpm),
            "source_device": source_device,
            "recorded_at": ts,
        }

    def get_latest_heart_rate(self) -> dict[str, Any] | None:
        if self.db is not None:
            for meth_name in ("get_latest_heart_rate", "latest_heart_rate"):
                meth = getattr(self.db, meth_name, None)
                if callable(meth):
                    try:
                        res = meth()
                        return dict(res) if res is not None else None
                    except Exception:
                        break

        try:
            with self._fallback_db_lock, self._connect_sqlite() as conn:
                row = conn.execute(
                    "SELECT id, bpm, source_device, recorded_at FROM heart_rates ORDER BY id DESC LIMIT 1"
                ).fetchone()
                return dict(row) if row else None
        except sqlite3.OperationalError:
            return None

    def create_research_report(self, topic: str, status: str = "queued") -> dict[str, Any]:
        now = utc_now_iso()
        if self.db is not None:
            for meth_name in ("create_research_report", "add_research_report"):
                meth = getattr(self.db, meth_name, None)
                if callable(meth):
                    try:
                        res = meth(topic=topic, status=status)
                        if isinstance(res, dict):
                            return res
                        return {
                            "id": res,
                            "topic": topic,
                            "status": status,
                            "summary": "",
                            "content": "",
                            "created_at": now,
                            "completed_at": None,
                        }
                    except Exception:
                        break

        with self._fallback_db_lock, self._connect_sqlite() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS research_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    status TEXT NOT NULL,
                    summary TEXT DEFAULT '',
                    content TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                )
                """
            )
            cur = conn.execute(
                """
                INSERT INTO research_reports (topic, status, summary, content, created_at, completed_at)
                VALUES (?, ?, '', '', ?, NULL)
                """,
                (topic, status, now),
            )
            conn.commit()
            report_id = cur.lastrowid
        return {
            "id": report_id,
            "topic": topic,
            "status": status,
            "summary": "",
            "content": "",
            "created_at": now,
            "completed_at": None,
        }

    def update_research_report(
        self,
        report_id: int,
        status: str,
        summary: str = "",
        content: str = "",
        completed_at: str | None = None,
    ) -> dict[str, Any] | None:
        done_ts = completed_at or (
            utc_now_iso() if status in {"completed", "failed", "unconfigured"} else None
        )
        if self.db is not None:
            meth = getattr(self.db, "update_research_report", None)
            if callable(meth):
                try:
                    res = meth(
                        report_id=report_id,
                        status=status,
                        summary=summary,
                        content=content,
                        completed_at=done_ts,
                    )
                    if isinstance(res, dict):
                        return res
                except Exception:
                    pass

        with self._fallback_db_lock, self._connect_sqlite() as conn:
            conn.execute(
                """
                UPDATE research_reports
                SET status = ?, summary = ?, content = ?, completed_at = ?
                WHERE id = ?
                """,
                (status, summary, content, done_ts, int(report_id)),
            )
            conn.commit()
            row = conn.execute(
                """
                SELECT id, topic, status, summary, content, created_at, completed_at
                FROM research_reports WHERE id = ?
                """,
                (int(report_id),),
            ).fetchone()
            return dict(row) if row else None

    def list_research_reports(self, limit: int = 50) -> list[dict[str, Any]]:
        if self.db is not None:
            for meth_name in ("list_research_reports", "get_research_reports"):
                meth = getattr(self.db, meth_name, None)
                if callable(meth):
                    try:
                        rows = meth(limit=limit)
                        if isinstance(rows, list):
                            return [dict(r) for r in rows]
                    except TypeError:
                        try:
                            rows = meth(limit)
                            if isinstance(rows, list):
                                return [dict(r) for r in rows]
                        except Exception:
                            break
                    except Exception:
                        break

        try:
            with self._fallback_db_lock, self._connect_sqlite() as conn:
                rows = conn.execute(
                    """
                    SELECT id, topic, status, summary, content, created_at, completed_at
                    FROM research_reports ORDER BY id DESC LIMIT ?
                    """,
                    (max(1, min(int(limit), 200)),),
                ).fetchall()
                return [dict(r) for r in rows]
        except sqlite3.OperationalError:
            return []

    def add_chat_message(
        self,
        role: str,
        content: str,
        actions: list[dict[str, Any]] | None = None,
        source: str = "app",
    ) -> dict[str, Any]:
        actions_list = actions or []
        now = utc_now_iso()
        if self.db is not None:
            meth = getattr(self.db, "add_chat_message", None)
            if callable(meth):
                try:
                    res = meth(role=role, content=content, actions=actions_list, source=source)
                    if isinstance(res, dict):
                        return res
                except Exception:
                    pass

        serialized = json.dumps(actions_list, ensure_ascii=False, default=str)
        with self._fallback_db_lock, self._connect_sqlite() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    actions_json TEXT DEFAULT '[]',
                    source TEXT DEFAULT 'app',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur = conn.execute(
                """
                INSERT INTO chat_messages (role, content, actions_json, source, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (role, content, serialized, source, now),
            )
            conn.commit()
            row_id = cur.lastrowid
        return {
            "id": row_id,
            "role": role,
            "content": content,
            "actions": actions_list,
            "source": source,
            "created_at": now,
        }

    def list_chat_messages(self, limit: int = 50) -> list[dict[str, Any]]:
        if self.db is not None:
            meth = getattr(self.db, "list_chat_messages", None)
            if callable(meth):
                try:
                    rows = meth(limit=limit)
                    if isinstance(rows, list):
                        return [dict(r) for r in rows]
                except Exception:
                    pass

        try:
            with self._fallback_db_lock, self._connect_sqlite() as conn:
                rows = conn.execute(
                    """
                    SELECT id, role, content, actions_json, source, created_at
                    FROM chat_messages ORDER BY id DESC LIMIT ?
                    """,
                    (max(1, min(int(limit), 200)),),
                ).fetchall()
                items: list[dict[str, Any]] = []
                for row in reversed(rows):
                    d = dict(row)
                    try:
                        d["actions"] = json.loads(d.pop("actions_json", "[]") or "[]")
                    except Exception:
                        d["actions"] = []
                    items.append(d)
                return items
        except sqlite3.OperationalError:
            return []

    def uptime_seconds(self) -> float:
        return round(max(0.0, time.time() - self.started_at), 2)

    def modules_summary(self) -> dict[str, str]:
        return dict(self.module_status)


def get_app_state(request: Request) -> AppState:
    """FastAPI dependency: uygulama AppState nesnesini döndürür."""
    state = getattr(request.app.state, "gece_lena", None)
    if state is None:
        state = AppState()
        request.app.state.gece_lena = state
    return state
