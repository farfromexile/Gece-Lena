"""FTS5 + hafif token/TF-IDF lokal benzerlik hibrit arama motoru."""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from .contradiction import tr_lower
from .db import GeceLenaDB
from .obsidian_sync import ObsidianSync

_TOKEN_RE = re.compile(r"[\wçğıöşüÇĞİÖŞÜ]+", re.UNICODE)

_TR_STOPWORDS = {
    "ve",
    "veya",
    "ile",
    "için",
    "bir",
    "bu",
    "şu",
    "o",
    "da",
    "de",
    "ki",
    "mi",
    "mı",
    "mu",
    "mü",
    "gibi",
    "daha",
    "en",
    "çok",
    "az",
    "ama",
    "fakat",
    "ancak",
    "olarak",
    "the",
    "and",
    "for",
    "of",
    "to",
    "in",
    "is",
}


def tokenize(text: str) -> list[str]:
    """Türkçe uyumlu basit token ayırıcı ve stopword filtresi."""
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(tr_lower(text or "")):
        if len(raw) < 2 or raw in _TR_STOPWORDS:
            continue
        tokens.append(raw)
        # Türkçe ekler için hafif ön-ek (kök yaklaşımı) tokeni
        if len(raw) >= 6:
            tokens.append(raw[:5])
    return tokens


def cosine_similarity(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    """İki seyrek TF-IDF vektörü arasındaki kosinüs benzerliğini hesaplar."""
    if not vec_a or not vec_b:
        return 0.0
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    dot = sum(weight * vec_b.get(term, 0.0) for term, weight in vec_a.items())
    if dot == 0.0:
        return 0.0
    norm_a = math.sqrt(sum(w * w for w in vec_a.values()))
    norm_b = math.sqrt(sum(w * w for w in vec_b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _recency_score(modified_iso: str) -> float:
    try:
        dt = datetime.fromisoformat(modified_iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0)
    except Exception:
        return 0.5
    return 1.0 / (1.0 + age_days / 30.0)


class HybridVectorStore:
    """Ağır ML modeli gerektirmeyen FTS5 + lokal TF-IDF hibrit arama motoru."""

    def __init__(self, db: GeceLenaDB) -> None:
        self.db = db
        self._fts = ObsidianSync(db, vault_path=None)
        self._signature: tuple[int, str] | None = None
        self._docs: dict[str, dict[str, Any]] = {}
        self._idf: dict[str, float] = {}
        self._doc_vectors: dict[str, dict[str, float]] = {}

    def _compute_signature(self) -> tuple[int, str]:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt, COALESCE(MAX(indexed_at), '') AS max_ts FROM notes_index"
            ).fetchone()
        return (int(row["cnt"]), str(row["max_ts"]))

    def rebuild_index(self) -> int:
        """notes_index içeriğinden bellek içi TF-IDF vektör indeksini yeniler."""
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT path, title, content, modified_at, indexed_at FROM notes_index"
            ).fetchall()

        self._docs = {}
        doc_tokens: dict[str, list[str]] = {}
        df_counter: Counter[str] = Counter()

        for row in rows:
            path = row["path"]
            # Başlık terimlerine 2x ağırlık ver
            tokens = tokenize(row["title"]) * 2 + tokenize(row["content"])
            doc_tokens[path] = tokens
            for term in set(tokens):
                df_counter[term] += 1
            self._docs[path] = {
                "path": path,
                "title": row["title"],
                "content": row["content"],
                "modified_at": row["modified_at"],
                "indexed_at": row["indexed_at"],
            }

        total_docs = max(1, len(rows))
        self._idf = {
            term: math.log((1.0 + total_docs) / (1.0 + df)) + 1.0
            for term, df in df_counter.items()
        }

        self._doc_vectors = {}
        for path, tokens in doc_tokens.items():
            counts = Counter(tokens)
            total_len = max(1, sum(counts.values()))
            self._doc_vectors[path] = {
                term: (count / total_len) * self._idf[term]
                for term, count in counts.items()
            }

        self._signature = self._compute_signature()
        return len(self._docs)

    def _ensure_index(self) -> None:
        if self._signature != self._compute_signature():
            self.rebuild_index()

    def _query_vector(self, query: str) -> dict[str, float]:
        tokens = tokenize(query)
        if not tokens:
            return {}
        counts = Counter(tokens)
        total_len = max(1, sum(counts.values()))
        return {
            term: (count / total_len) * self._idf.get(term, 1.0)
            for term, count in counts.items()
        }

    def search(
        self,
        query: str,
        limit: int = 10,
        *,
        fts_weight: float = 0.55,
        tfidf_weight: float = 0.35,
        recency_weight: float = 0.10,
    ) -> list[dict[str, Any]]:
        """FTS5 skoru, TF-IDF kosinüs benzerliği ve güncellik ağırlığı ile hibrit arama."""
        self._ensure_index()
        safe_limit = max(1, min(int(limit), 100))
        if not self._docs:
            return []

        fts_hits = self._fts.search_notes(query, limit=min(100, safe_limit * 5))
        fts_scores = {item["path"]: float(item["bm25_score"]) for item in fts_hits}
        fts_snippets = {item["path"]: item["snippet"] for item in fts_hits}

        q_vec = self._query_vector(query)
        results: list[dict[str, Any]] = []

        for path, doc in self._docs.items():
            fts_score = fts_scores.get(path, 0.0)
            tfidf_score = cosine_similarity(q_vec, self._doc_vectors.get(path, {}))
            if fts_score == 0.0 and tfidf_score == 0.0 and (query or "").strip():
                continue
            rec_score = _recency_score(doc["modified_at"])
            total = (
                (fts_weight * fts_score)
                + (tfidf_weight * tfidf_score)
                + (recency_weight * rec_score)
            )
            snippet = fts_snippets.get(path) or (doc["content"][:220].replace("\n", " ").strip())
            results.append(
                {
                    "path": path,
                    "title": doc["title"],
                    "snippet": snippet,
                    "modified_at": doc["modified_at"],
                    "score": round(total, 4),
                    "fts_score": round(fts_score, 4),
                    "tfidf_score": round(tfidf_score, 4),
                    "recency_score": round(rec_score, 4),
                }
            )

        results.sort(key=lambda item: (item["score"], item["modified_at"]), reverse=True)
        return results[:safe_limit]


VectorStore = HybridVectorStore
