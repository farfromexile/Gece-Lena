"""Obsidian kasası (vault) için çift yönlü FTS5 senkronizasyon ve izleme modülü."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .db import GeceLenaDB, utc_now_iso

_IGNORED_DIRS = {".obsidian", ".trash", ".git", "__pycache__", "node_modules"}
_TOKEN_RE = re.compile(r"[\wçğıöşüÇĞİÖŞÜ]+", re.UNICODE)


def _extract_title(content: str, fallback: str) -> str:
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            if heading:
                return heading
    return fallback


def _build_fts_query(query: str) -> str:
    tokens = [tok for tok in _TOKEN_RE.findall(query or "") if len(tok) >= 1]
    if not tokens:
        return ""
    parts = [f'"{tok}"*' for tok in tokens]
    return " OR ".join(parts)


def _make_snippet(content: str, query: str, max_len: int = 220) -> str:
    text = re.sub(r"\s+", " ", content or "").strip()
    if len(text) <= max_len:
        return text
    tokens = _TOKEN_RE.findall(query.lower())
    low = text.lower()
    pos = -1
    for tok in tokens:
        idx = low.find(tok)
        if idx != -1:
            pos = idx
            break
    if pos == -1:
        return text[:max_len].rstrip() + "..."
    start = max(0, pos - 60)
    end = min(len(text), start + max_len)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet


def _recency_score(modified_iso: str) -> float:
    try:
        dt = datetime.fromisoformat(modified_iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0)
    except Exception:
        return 0.5
    return 1.0 / (1.0 + age_days / 30.0)


class ObsidianSync:
    """Obsidian Markdown dosyalarını SQLite notes_index + notes_fts ile senkronize eder."""

    def __init__(self, db: GeceLenaDB, vault_path: str | Path | None = None) -> None:
        self.db = db
        self.vault_path: Path | None = Path(vault_path).resolve() if vault_path else None
        self._observer: Any = None
        self._watching = False

    @property
    def is_watching(self) -> bool:
        return self._watching

    def _is_ignored(self, path: Path) -> bool:
        if self.vault_path is None:
            return True
        try:
            rel_parts = path.resolve().relative_to(self.vault_path).parts
        except ValueError:
            return True
        return any(part in _IGNORED_DIRS for part in rel_parts)

    def _index_single_file(self, md_path: Path) -> str:
        """Tek bir Markdown dosyasını indeksler; 'indexed', 'updated' veya 'skipped' döner."""
        assert self.vault_path is not None
        rel_path = md_path.resolve().relative_to(self.vault_path).as_posix()
        stat = md_path.stat()
        modified_iso = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(
            timespec="seconds"
        )
        content = md_path.read_text(encoding="utf-8", errors="replace")
        title = _extract_title(content, md_path.stem)
        now = utc_now_iso()

        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT modified_at, content FROM notes_index WHERE path = ?",
                (rel_path,),
            ).fetchone()
            action = "indexed"
            if existing is not None:
                if existing["modified_at"] == modified_iso and existing["content"] == content:
                    return "skipped"
                action = "updated"

            conn.execute(
                """
                INSERT INTO notes_index (path, title, content, modified_at, indexed_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET
                    title = excluded.title,
                    content = excluded.content,
                    modified_at = excluded.modified_at,
                    indexed_at = excluded.indexed_at
                """,
                (rel_path, title, content, modified_iso, now),
            )
            if self.db.fts_enabled:
                conn.execute("DELETE FROM notes_fts WHERE path = ?", (rel_path,))
                conn.execute(
                    "INSERT INTO notes_fts (path, title, content) VALUES (?, ?, ?)",
                    (rel_path, title, content),
                )
        return action

    def _remove_indexed_path(self, rel_path: str) -> bool:
        with self.db.connection() as conn:
            cur = conn.execute("DELETE FROM notes_index WHERE path = ?", (rel_path,))
            if self.db.fts_enabled:
                conn.execute("DELETE FROM notes_fts WHERE path = ?", (rel_path,))
        return cur.rowcount > 0

    def sync_once(self) -> dict[str, Any]:
        """Vault altındaki tüm .md dosyalarını tarar ve notes_index + notes_fts tablolarını günceller."""
        if self.vault_path is None:
            return {
                "ok": False,
                "vault_path": "",
                "scanned": 0,
                "indexed": 0,
                "updated": 0,
                "removed": 0,
                "skipped": 0,
                "total": 0,
                "error": "Obsidian vault_path yapılandırılmamış.",
            }
        if not self.vault_path.exists():
            return {
                "ok": False,
                "vault_path": str(self.vault_path),
                "scanned": 0,
                "indexed": 0,
                "updated": 0,
                "removed": 0,
                "skipped": 0,
                "total": 0,
                "error": f"Obsidian kasası bulunamadı: {self.vault_path}",
            }

        scanned = 0
        indexed = 0
        updated = 0
        skipped = 0
        seen_paths: set[str] = set()

        for md_path in sorted(self.vault_path.rglob("*.md")):
            if not md_path.is_file() or self._is_ignored(md_path):
                continue
            scanned += 1
            rel_path = md_path.resolve().relative_to(self.vault_path).as_posix()
            seen_paths.add(rel_path)
            status = self._index_single_file(md_path)
            if status == "indexed":
                indexed += 1
            elif status == "updated":
                updated += 1
            else:
                skipped += 1

        with self.db.connection() as conn:
            rows = conn.execute("SELECT path FROM notes_index").fetchall()
            existing_paths = {row["path"] for row in rows}

        stale_paths = existing_paths - seen_paths
        removed = 0
        for stale in stale_paths:
            if self._remove_indexed_path(stale):
                removed += 1

        return {
            "ok": True,
            "vault_path": str(self.vault_path),
            "scanned": scanned,
            "indexed": indexed,
            "updated": updated,
            "skipped": skipped,
            "removed": removed,
            "total": len(seen_paths),
            "fts_enabled": self.db.fts_enabled,
            "synced_at": utc_now_iso(),
        }

    def search_notes(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        """FTS5 ve güncellik ağırlıklı not araması gerçekleştirir."""
        clean_query = (query or "").strip()
        safe_limit = max(1, min(int(limit), 100))
        if not clean_query:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT path, title, content, modified_at, indexed_at
                    FROM notes_index
                    ORDER BY modified_at DESC
                    LIMIT ?
                    """,
                    (safe_limit,),
                ).fetchall()
            return [
                {
                    "path": r["path"],
                    "title": r["title"],
                    "snippet": _make_snippet(r["content"], ""),
                    "content": r["content"],
                    "modified_at": r["modified_at"],
                    "indexed_at": r["indexed_at"],
                    "score": round(_recency_score(r["modified_at"]), 4),
                    "bm25_score": 0.0,
                    "recency_boost": round(_recency_score(r["modified_at"]), 4),
                }
                for r in rows
            ]

        rows: list[Any] = []
        used_fts = False
        if self.db.fts_enabled:
            fts_query = _build_fts_query(clean_query)
            if fts_query:
                try:
                    with self.db.connection() as conn:
                        rows = conn.execute(
                            """
                            SELECT
                                n.path,
                                n.title,
                                n.content,
                                n.modified_at,
                                n.indexed_at,
                                bm25(notes_fts, 0.0, 2.0, 1.0) AS rank
                            FROM notes_fts
                            JOIN notes_index n ON n.path = notes_fts.path
                            WHERE notes_fts MATCH ?
                            ORDER BY rank ASC
                            LIMIT ?
                            """,
                            (fts_query, safe_limit * 3),
                        ).fetchall()
                    used_fts = True
                except Exception:
                    rows = []

        if not used_fts or not rows:
            like = f"%{clean_query}%"
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT path, title, content, modified_at, indexed_at, 0.0 AS rank
                    FROM notes_index
                    WHERE title LIKE ? OR content LIKE ? OR path LIKE ?
                    ORDER BY modified_at DESC
                    LIMIT ?
                    """,
                    (like, like, like, safe_limit * 2),
                ).fetchall()

        results: list[dict[str, Any]] = []
        query_low = clean_query.lower()
        for row in rows:
            raw_bm25 = abs(float(row["rank"])) if used_fts else 0.5
            bm25_norm = raw_bm25 / (1.0 + raw_bm25)
            recency = _recency_score(row["modified_at"])
            exact_boost = 0.25 if query_low in row["title"].lower() else (
                0.1 if query_low in row["content"].lower() else 0.0
            )
            final_score = round((0.65 * bm25_norm) + (0.25 * recency) + exact_boost, 4)
            results.append(
                {
                    "path": row["path"],
                    "title": row["title"],
                    "snippet": _make_snippet(row["content"], clean_query),
                    "content": row["content"],
                    "modified_at": row["modified_at"],
                    "indexed_at": row["indexed_at"],
                    "score": final_score,
                    "bm25_score": round(bm25_norm, 4),
                    "recency_boost": round(recency, 4),
                }
            )

        results.sort(key=lambda item: (item["score"], item["modified_at"]), reverse=True)
        return results[:safe_limit]

    def write_note(
        self,
        relative_path: str,
        content: str,
        index_immediately: bool = True,
    ) -> Path:
        """Vault içine path traversal korumalı güvenli Markdown dosyası yazar."""
        if self.vault_path is None:
            raise ValueError("Obsidian vault_path yapılandırılmamış.")
        raw_rel = (relative_path or "").strip()
        if not raw_rel:
            raise ValueError("Not yolu boş olamaz.")

        rel_candidate = Path(raw_rel)
        if rel_candidate.is_absolute():
            raise ValueError("Güvenlik hatası: Mutlak yol kullanılamaz.")

        # Windows ve POSIX ayraçlarını normalize et
        if any(part == ".." for part in rel_candidate.parts):
            raise ValueError("Güvenlik hatası: Path traversal ('..') yasaktır.")

        target = (self.vault_path / rel_candidate).resolve()
        try:
            target.relative_to(self.vault_path)
        except ValueError as exc:
            raise ValueError("Güvenlik hatası: Hedef yol Obsidian kasası dışında.") from exc

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

        if index_immediately and target.suffix.lower() == ".md":
            self._index_single_file(target)
        return target

    def start_watching(self) -> bool:
        """watchdog mevcutsa vault klasörünü gerçek zamanlı izlemeye başlar."""
        if self._watching:
            return True
        if self.vault_path is None or not self.vault_path.exists():
            return False

        try:
            from watchdog.events import FileSystemEventHandler
            from watchdog.observers import Observer
        except ImportError:
            return False

        sync_ref = self

        class _MarkdownEventHandler(FileSystemEventHandler):
            def _handle_upsert(self, src_path: str) -> None:
                p = Path(src_path)
                if p.suffix.lower() != ".md" or not p.is_file() or sync_ref._is_ignored(p):
                    return
                try:
                    sync_ref._index_single_file(p)
                except Exception:
                    pass

            def _handle_delete(self, src_path: str) -> None:
                p = Path(src_path)
                if p.suffix.lower() != ".md" or sync_ref.vault_path is None:
                    return
                try:
                    rel = p.resolve().relative_to(sync_ref.vault_path).as_posix()
                    sync_ref._remove_indexed_path(rel)
                except Exception:
                    pass

            def on_created(self, event: Any) -> None:
                if not event.is_directory:
                    self._handle_upsert(event.src_path)

            def on_modified(self, event: Any) -> None:
                if not event.is_directory:
                    self._handle_upsert(event.src_path)

            def on_deleted(self, event: Any) -> None:
                if not event.is_directory:
                    self._handle_delete(event.src_path)

            def on_moved(self, event: Any) -> None:
                if not event.is_directory:
                    self._handle_delete(event.src_path)
                    self._handle_upsert(event.dest_path)

        observer = Observer()
        observer.schedule(_MarkdownEventHandler(), str(self.vault_path), recursive=True)
        observer.start()
        self._observer = observer
        self._watching = True
        return True

    def stop_watching(self) -> None:
        """Aktif watchdog izleyicisini güvenli şekilde durdurur."""
        if self._observer is not None:
            try:
                self._observer.stop()
                self._observer.join(timeout=5.0)
            except Exception:
                pass
            self._observer = None
        self._watching = False
