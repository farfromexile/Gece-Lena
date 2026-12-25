"""Zaman damgalı aktif gerçekler (Temporal Memory) deposu."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .db import GeceLenaDB, utc_now_iso


GECE_LENA_PERSONA_HEADER = (
    "### Asistan Kimliği: Gece Lena\n"
    "- Ad: **Gece Lena** (hitaplar: Gece, Lena, Gece Lena)\n"
    "- Rol & Kişilik: Kullanıcının \"kızım\" olarak gördüğü, sıcak, sadık, zeki ve doğal "
    "Türkçe konuşan kişisel asistan. Kullanıcıya samimi ve saygılı biçimde \"Nihat\" veya "
    "\"Burak\" diye hitap eder; yanıtlarında yalnızca güncel aktif gerçekleri esas alır."
)


class ActiveFactsStore:
    """Aktif/eski (superseded) gerçekleri izleyen SQLite hafıza deposu."""

    def __init__(self, db: GeceLenaDB) -> None:
        self.db = db

    @staticmethod
    def _clean(text: str, field_name: str) -> str:
        value = str(text).strip()
        if not value:
            raise ValueError(f"{field_name} alanı boş olamaz.")
        return value

    def set_fact(
        self,
        subject: str,
        key: str,
        value: str,
        source: str = "user",
        confidence: float = 1.0,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Yeni aktif gerçek ekler; aynı (subject, key) için mevcut aktif satırları superseded yapar."""
        clean_subject = self._clean(subject, "subject")
        clean_key = self._clean(key, "key")
        clean_value = self._clean(value, "value")
        clean_source = str(source).strip() or "user"
        conf = max(0.0, min(1.0, float(confidence)))
        now = utc_now_iso()

        with self.db.connection() as conn:
            conn.execute(
                """
                UPDATE active_facts
                SET status = 'superseded', valid_to = ?
                WHERE subject = ? AND key = ? AND status = 'active'
                """,
                (now, clean_subject, clean_key),
            )
            cur = conn.execute(
                """
                INSERT INTO active_facts
                    (subject, key, value, valid_from, valid_to, status, source, confidence, reason)
                VALUES (?, ?, ?, ?, NULL, 'active', ?, ?, ?)
                """,
                (clean_subject, clean_key, clean_value, now, clean_source, conf, reason),
            )
            row = conn.execute(
                "SELECT * FROM active_facts WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
        return dict(row)

    def apply_opinion_change(
        self,
        subject: str,
        key: str,
        new_value: str,
        reason: str | None = None,
        source: str = "user",
        confidence: float = 1.0,
    ) -> dict[str, Any]:
        """Fikir değişikliğini uygular; eski ve yeni aktif kaydı birlikte döndürür."""
        clean_subject = self._clean(subject, "subject")
        clean_key = self._clean(key, "key")
        clean_new = self._clean(new_value, "new_value")
        clean_source = str(source).strip() or "user"
        conf = max(0.0, min(1.0, float(confidence)))
        now = utc_now_iso()

        with self.db.connection() as conn:
            prev_rows = conn.execute(
                """
                SELECT * FROM active_facts
                WHERE subject = ? AND key = ? AND status = 'active'
                ORDER BY id DESC
                """,
                (clean_subject, clean_key),
            ).fetchall()

            prev_id = prev_rows[0]["id"] if prev_rows else None
            old_value = prev_rows[0]["value"] if prev_rows else None
            superseded_count = len(prev_rows)

            if prev_rows:
                conn.execute(
                    """
                    UPDATE active_facts
                    SET status = 'superseded', valid_to = ?
                    WHERE subject = ? AND key = ? AND status = 'active'
                    """,
                    (now, clean_subject, clean_key),
                )

            cur = conn.execute(
                """
                INSERT INTO active_facts
                    (subject, key, value, valid_from, valid_to, status, source, confidence, reason)
                VALUES (?, ?, ?, ?, NULL, 'active', ?, ?, ?)
                """,
                (clean_subject, clean_key, clean_new, now, clean_source, conf, reason),
            )

            new_row = conn.execute(
                "SELECT * FROM active_facts WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
            previous_row = (
                conn.execute(
                    "SELECT * FROM active_facts WHERE id = ?",
                    (prev_id,),
                ).fetchone()
                if prev_id is not None
                else None
            )

        previous_dict = dict(previous_row) if previous_row is not None else None
        current_dict = dict(new_row)
        return {
            "changed": old_value != clean_new,
            "subject": clean_subject,
            "key": clean_key,
            "old_value": old_value,
            "new_value": clean_new,
            "previous": previous_dict,
            "current": current_dict,
            "superseded_count": superseded_count,
            "reason": reason,
        }

    def get_active_facts(self, subject: str | None = None) -> list[dict[str, Any]]:
        """Yalnızca status='active' olan güncel gerçekleri döndürür."""
        with self.db.connection() as conn:
            if subject is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM active_facts
                    WHERE status = 'active' AND subject = ?
                    ORDER BY key ASC, id DESC
                    """,
                    (str(subject).strip(),),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM active_facts
                    WHERE status = 'active'
                    ORDER BY subject ASC, key ASC, id DESC
                    """
                ).fetchall()
        return [dict(r) for r in rows]

    def get_fact(self, subject: str, key: str) -> dict[str, Any] | None:
        """Belirli (subject, key) için tekil aktif kaydı döndürür."""
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT * FROM active_facts
                WHERE subject = ? AND key = ? AND status = 'active'
                ORDER BY id DESC
                LIMIT 1
                """,
                (str(subject).strip(), str(key).strip()),
            ).fetchone()
        return dict(row) if row is not None else None

    def get_history(self, subject: str, key: str) -> list[dict[str, Any]]:
        """Belirli (subject, key) için eski (superseded) ve aktif tüm geçmişi döndürür."""
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM active_facts
                WHERE subject = ? AND key = ?
                ORDER BY id ASC
                """,
                (str(subject).strip(), str(key).strip()),
            ).fetchall()
        return [dict(r) for r in rows]

    def build_prompt_context(
        self,
        subject: str | None = None,
        *,
        include_persona: bool = True,
    ) -> str:
        """LLM sistem bağlamına enjekte edilmeye hazır Gece Lena kimliği ve güncel gerçekler özeti."""
        facts = self.get_active_facts(subject=subject)
        sections: list[str] = []
        if include_persona:
            sections.append(GECE_LENA_PERSONA_HEADER)

        if not facts:
            sections.append("Güncel aktif gerçek kaydı bulunmuyor.")
            return "\n\n".join(sections)

        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for fact in facts:
            grouped[fact["subject"]].append(fact)

        lines = ["### Güncel Aktif Gerçekler (Eski/superseded kararlar hariç)"]
        for subj in sorted(grouped):
            lines.append(f"\n[{subj}]")
            for item in grouped[subj]:
                reason_suffix = f" (neden: {item['reason']})" if item.get("reason") else ""
                lines.append(f"- {item['key']}: {item['value']}{reason_suffix}")
        sections.append("\n".join(lines))
        return "\n\n".join(sections)
