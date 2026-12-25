"""Gemini REST API araştırma, dekont ayrıştırma ve ekran yorumlama istemcisi.

`httpx` üzerinden ücretsiz katman Gemini REST API çağrısı yapar. API anahtarı
veya `httpx` paketi eksikse açıklayıcı Türkçe JSON sözlüğü döndürür.
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

try:
    import httpx
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    httpx = None  # type: ignore[assignment]

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiResearchClient:
    """Gemini API tabanlı araştırma, OCR ve görsel analiz istemcisi."""

    def __init__(self, api_key: str = "", model: str = "gemini-3.5-flash-lite") -> None:
        self.api_key = (api_key or "").strip()
        self.model = (model or "gemini-3.5-flash-lite").strip()

    def is_configured(self) -> bool:
        """Gemini API anahtarının tanımlı olup olmadığını döndürür."""
        return bool(self.api_key)

    def _missing_config_response(self) -> dict[str, Any]:
        return {
            "ok": False,
            "configured": False,
            "error": "gemini_not_configured",
            "message": (
                "Gemini API anahtarı eksik (GEMINI_API_KEY). "
                ".env dosyasına ücretsiz Gemini API anahtarınızı ekleyin."
            ),
        }

    def _missing_dependency_response(self) -> dict[str, Any]:
        return {
            "ok": False,
            "configured": self.is_configured(),
            "error": "httpx_not_installed",
            "message": (
                "Gemini REST API çağrısı için 'httpx' paketi kurulu değil. "
                "Kurmak için: pip install httpx"
            ),
        }

    def _generate_content(self, parts: list[dict[str, Any]], timeout: float = 45.0) -> dict[str, Any]:
        if not self.is_configured():
            return self._missing_config_response()
        if httpx is None:
            return self._missing_dependency_response()

        url = f"{GEMINI_API_BASE}/{self.model}:generateContent"
        payload = {"contents": [{"parts": parts}]}
        try:
            resp = httpx.post(
                url,
                params={"key": self.api_key},
                json=payload,
                timeout=timeout,
            )
            if resp.status_code >= 400:
                return {
                    "ok": False,
                    "error": "gemini_http_error",
                    "status_code": resp.status_code,
                    "detail": resp.text[:500],
                    "message": f"Gemini API HTTP hatası ({resp.status_code}).",
                }
            data = resp.json()
            candidates = data.get("candidates") or []
            text_chunks: list[str] = []
            if candidates:
                for part in candidates[0].get("content", {}).get("parts", []):
                    if isinstance(part, dict) and part.get("text"):
                        text_chunks.append(str(part["text"]))
            text = "\n".join(text_chunks).strip()
            return {"ok": True, "model": self.model, "text": text, "raw": data}
        except Exception as exc:
            return {
                "ok": False,
                "error": "gemini_request_error",
                "detail": str(exc),
                "message": f"Gemini API isteği başarısız: {exc}",
            }

    @staticmethod
    def _extract_json(text: str) -> dict[str, Any] | None:
        if not text:
            return None
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None

    def run_research(self, topic: str) -> dict[str, Any]:
        """Verilen konu hakkında yapılandırılmış Türkçe araştırma raporu üretir."""
        cleaned = (topic or "").strip()
        if not cleaned:
            return {
                "ok": False,
                "error": "empty_topic",
                "message": "Araştırma konusu boş olamaz.",
            }
        prompt = (
            "Sen Gece Lena'sın — kullanıcının 'kızım' diye gördüğü, sıcak, sadık, zeki ve "
            "doğal Türkçe konuşan kişisel yapay zeka asistanısın. Kullanıcıya KESİNLİKLE "
            "'baba' veya 'babacığım' deme; sadece 'Nihat' veya 'Burak' diye hitap et. "
            "Aşağıdaki konu hakkında net, doğru, başlıklandırılmış ve Türkçe bir araştırma "
            "raporu hazırla. Sonuna kısa bir 'Özet' ve 'Önerilen Sonraki Adımlar' bölümü ekle.\n\n"
            f"Konu: {cleaned}"
        )
        res = self._generate_content([{"text": prompt}], timeout=60.0)
        if not res.get("ok"):
            return res
        text = res.get("text", "")
        summary = text.splitlines()[0][:240] if text else ""
        return {
            "ok": True,
            "model": self.model,
            "topic": cleaned,
            "summary": summary,
            "content": text,
            "message": f"Araştırma raporu hazırlandı: {cleaned}",
        }

    def parse_receipt_image(
        self,
        image_bytes: bytes,
        mime_type: str = "image/jpeg",
    ) -> dict[str, Any]:
        """Dekont/fiş görselinden yapılandırılmış harcama JSON'u çıkarır."""
        if not image_bytes:
            return {
                "ok": False,
                "error": "empty_image",
                "message": "Dekont görseli boş.",
            }
        encoded = base64.b64encode(image_bytes).decode("ascii")
        prompt = (
            "Bu fiş veya dekont görselini oku ve SADECE geçerli bir JSON nesnesi döndür. "
            "Alanlar: date (YYYY-MM-DD veya null), amount (sayı), currency (TRY/USD/EUR), "
            "merchant (mağaza/kurum adı), category (yemek/kahve/market/ulasim/fatura/genel), "
            "note (kısa özet)."
        )
        res = self._generate_content(
            [
                {"text": prompt},
                {"inline_data": {"mime_type": mime_type, "data": encoded}},
            ],
            timeout=45.0,
        )
        if not res.get("ok"):
            return res
        parsed = self._extract_json(res.get("text", ""))
        return {
            "ok": True,
            "model": self.model,
            "parsed": parsed,
            "raw_text": res.get("text", ""),
            "message": "Dekont görseli çözümlendi." if parsed else "Metin alındı, JSON ayrıştırılamadı.",
        }

    def describe_screenshot(
        self,
        image_bytes: bytes,
        question: str = "Ekranda ne var?",
    ) -> dict[str, Any]:
        """Bilgisayar ekran görüntüsünü Türkçe olarak yorumlar."""
        if not image_bytes:
            return {
                "ok": False,
                "error": "empty_image",
                "message": "Ekran görüntüsü verisi boş.",
            }
        encoded = base64.b64encode(image_bytes).decode("ascii")
        prompt = (
            "Sen Gece Lena'sın — sıcak, sadık ve zeki kişisel asistan (kullanıcının 'kızım' "
            "dediği yardımcısı). Kullanıcıya KESİNLİKLE 'baba' veya 'babacığım' deme; sadece "
            "'Nihat' veya 'Burak' diye hitap et. "
            "Bu bilgisayar ekran görüntüsünü kısa, net ve doğal Türkçe olarak yanıtla.\n"
            f"Soru: {question or 'Ekranda ne var?'}"
        )
        res = self._generate_content(
            [
                {"text": prompt},
                {"inline_data": {"mime_type": "image/jpeg", "data": encoded}},
            ],
            timeout=45.0,
        )
        if not res.get("ok"):
            return res
        return {
            "ok": True,
            "model": self.model,
            "question": question,
            "answer": res.get("text", ""),
            "message": "Ekran görüntüsü yorumlandı.",
        }
