"""Türkçe metinden hızlı harcama ayrıştırma ve Gemini Vision dekont normalizer."""

from __future__ import annotations

import json
import re
from datetime import date as date_cls
from typing import Any

from .contradiction import tr_lower
from .expense_tracker import normalize_currency

_CATEGORY_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (
        (
            "kahve",
            "starbucks",
            "espresso",
            "latte",
            "americano",
            "çay",
            "restoran",
            "yemek",
            "döner",
            "burger",
            "pizza",
            "kebap",
            "lokanta",
            "kafe",
            "cafe",
            "getir yemek",
            "yemeksepeti",
        ),
        "yeme-icme",
    ),
    (
        (
            "market",
            "migros",
            "bim",
            "a101",
            "şok",
            "sok",
            "carrefour",
            "getir",
            "manav",
            "fırın",
            "bakkal",
        ),
        "market",
    ),
    (
        (
            "sigara",
            "tütün",
            "tutun",
            "tekel",
            "marlboro",
            "parliament",
            "winston",
            "camel",
        ),
        "sigara",
    ),
    (
        (
            "benzin",
            "akaryakıt",
            "opet",
            "shell",
            "bp",
            "taksi",
            "uber",
            "bitaksi",
            "metro",
            "otobüs",
            "iett",
            "istanbulkart",
            "otopark",
            "bilet",
        ),
        "ulasim",
    ),
    (
        (
            "spotify",
            "netflix",
            "youtube",
            "icloud",
            "google one",
            "chatgpt",
            "abonelik",
            "üyelik",
            "domain",
            "hosting",
            "sunucu",
        ),
        "abonelik",
    ),
    (
        (
            "steam",
            "oyun",
            "sinema",
            "konser",
            "epic",
            "playstation",
            "xbox",
        ),
        "eglence",
    ),
    (
        (
            "eczane",
            "hastane",
            "ilaç",
            "doktor",
            "diş",
            "sağlık",
        ),
        "saglik",
    ),
    (
        (
            "amazon",
            "hepsiburada",
            "trendyol",
            "teknosa",
            "mediamarkt",
            "klavye",
            "mouse",
            "monitör",
            "kablo",
            "elektronik",
            "donanım",
        ),
        "teknoloji",
    ),
    (
        (
            "kira",
            "aidat",
            "elektrik",
            "su faturası",
            "doğalgaz",
            "internet",
            "turkcell",
            "vodafone",
            "türk telekom",
            "fatura",
            "ikea",
        ),
        "ev",
    ),
    (
        ("giyim", "ayakkabı", "pantolon", "tişört", "zara", "h&m", "lcw", "defacto"),
        "giyim",
    ),
]

_TR_CASE_SUFFIX_RE = re.compile(
    r"(?:'(?:ye|ya|e|a|te|ta|de|da|den|dan|ten|tan|i|ı|u|ü|in|ın|un|ün|ye|ya)|"
    r"(?:ye|ya|te|ta|de|da))$",
    re.IGNORECASE | re.UNICODE,
)

_TRAILING_VERB_RE = re.compile(
    r"\b(?:verdim|harcadım|ödedim|aldım|gitti|tutt[uı]|yaptım|kesti|çekti|yatırdım)\b",
    re.IGNORECASE | re.UNICODE,
)

_AMOUNT_PATTERN = re.compile(
    r"(?P<prefix>₺|\$|€|£)?\s*"
    r"(?P<num>\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{1,2})|\d+(?:[.,]\d{1,2})?)\s*"
    r"(?P<suffix>TL|TRY|TRL|lira|₺|USD|dolar|\$|EUR|euro|€|GBP|sterlin|£)?",
    re.IGNORECASE | re.UNICODE,
)


def parse_amount_value(raw_num: str | float | int | None) -> float | None:
    """Türkçe (1.250,50) veya İngilizce (1,250.50) sayı biçimini float'a çevirir."""
    if raw_num is None or isinstance(raw_num, bool):
        return None
    if isinstance(raw_num, (int, float)):
        return round(float(raw_num), 2) if raw_num > 0 else None

    cleaned = str(raw_num).strip()
    cleaned = re.sub(r"[^\d.,-]", "", cleaned)
    if not cleaned:
        return None

    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            # 1.250,50 -> 1250.50
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            # 1,250.50 -> 1250.50
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        if len(parts) == 2 and len(parts[1]) in {1, 2}:
            cleaned = cleaned.replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "." in cleaned:
        parts = cleaned.split(".")
        if len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) >= 1:
            cleaned = cleaned.replace(".", "")

    try:
        value = round(float(cleaned), 2)
    except ValueError:
        return None
    return value if value > 0 else None


def infer_category(text: str) -> str:
    """Metin veya işletme adına göre kategori tahmin eder."""
    low = tr_lower(text or "")
    for keywords, category in _CATEGORY_KEYWORDS:
        if any(kw in low for kw in keywords):
            return category
    return "genel"


def normalize_date_str(raw_date: str | None) -> str:
    """Tarih metnini YYYY-MM-DD biçimine normalize eder."""
    if not raw_date:
        return date_cls.today().isoformat()
    text = str(raw_date).strip()
    iso_match = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
    if iso_match:
        y, m, d = (int(g) for g in iso_match.groups())
        if 1 <= m <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{m:02d}-{d:02d}"
    dmy_match = re.search(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", text)
    if dmy_match:
        d, m, y = (int(g) for g in dmy_match.groups())
        if 1 <= m <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{m:02d}-{d:02d}"
    return date_cls.today().isoformat()


def _clean_merchant_candidate(text: str) -> str:
    cleaned = _TRAILING_VERB_RE.sub("", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,;:\"'()-")
    cleaned = re.sub(r"^(?:bugün|dün|az\s+önce)\s+", "", cleaned, flags=re.IGNORECASE | re.UNICODE)
    words = cleaned.split()
    if words:
        first = _TR_CASE_SUFFIX_RE.sub("", words[0]).strip("'")
        if len(first) >= 2:
            words[0] = first
        # "kahveye" tek kelime ise temizlenmiş halini koru
        if len(words) == 1:
            return words[0]
        return " ".join(words)
    return "Genel Harcama"


def parse_expense_text(text: str) -> dict[str, Any] | None:
    """Türkçe doğal dil harcama cümlesini yapılandırılmış kayda dönüştürür.

    Örnek: "kahveye 140 TL verdim" -> {amount: 140.0, currency: "TRY", merchant: "kahve", ...}
    """
    raw = (text or "").strip()
    if not raw:
        return None

    best_match: re.Match[str] | None = None
    best_score = -1
    for match in _AMOUNT_PATTERN.finditer(raw):
        prefix = (match.group("prefix") or "").strip()
        suffix = (match.group("suffix") or "").strip()
        num_val = parse_amount_value(match.group("num"))
        if num_val is None:
            continue
        score = 1
        if prefix or suffix:
            score += 5
        if "," in match.group("num") or "." in match.group("num"):
            score += 1
        if score > best_score:
            best_score = score
            best_match = match

    if best_match is None:
        return None

    amount = parse_amount_value(best_match.group("num"))
    if amount is None:
        return None

    raw_cur = best_match.group("prefix") or best_match.group("suffix") or "TRY"
    currency = normalize_currency(raw_cur)

    # Tutar ifadesini çıkararak işletme/açıklama kısmını al
    before = raw[: best_match.start()].strip()
    after = raw[best_match.end() :].strip()
    remainder = f"{before} {after}".strip()
    merchant = _clean_merchant_candidate(remainder)
    category = infer_category(f"{merchant} {raw}")

    return {
        "date": date_cls.today().isoformat(),
        "amount": amount,
        "currency": currency,
        "merchant": merchant,
        "category": category,
        "note": raw,
        "source": "text",
        "confidence": 0.9 if best_score >= 6 else 0.7,
    }


def _pick_first(data: dict[str, Any], *keys: str) -> Any:
    lower_map = {str(k).lower(): v for k, v in data.items()}
    for key in keys:
        if key.lower() in lower_map and lower_map[key.lower()] not in (None, ""):
            return lower_map[key.lower()]
    return None


def _parse_json_payload(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def normalize_receipt_data(
    raw: dict[str, Any] | str | None,
    fallback_text: str = "",
) -> dict[str, Any]:
    """Gemini Vision veya OCR çıktısını standart harcama sözlüğüne dönüştürür."""
    parsed_dict: dict[str, Any] | None = None
    if isinstance(raw, dict):
        parsed_dict = raw
    elif isinstance(raw, str):
        parsed_dict = _parse_json_payload(raw)
        if parsed_dict is None and not fallback_text:
            fallback_text = raw

    if parsed_dict is not None:
        raw_amount = _pick_first(
            parsed_dict, "amount", "total", "tutar", "toplam", "grand_total", "price"
        )
        amount = parse_amount_value(raw_amount)
        if amount is not None:
            merchant = str(
                _pick_first(
                    parsed_dict,
                    "merchant",
                    "store",
                    "vendor",
                    "isletme",
                    "magaza",
                    "business",
                    "name",
                )
                or "Bilinmeyen İşletme"
            ).strip()
            raw_cur = _pick_first(parsed_dict, "currency", "para_birimi", "curr")
            if not raw_cur and isinstance(raw_amount, str):
                cur_match = re.search(r"(TL|TRY|USD|EUR|GBP|₺|\$|€|£)", raw_amount, re.IGNORECASE)
                raw_cur = cur_match.group(1) if cur_match else "TRY"
            currency = normalize_currency(str(raw_cur) if raw_cur else "TRY")
            raw_note = str(
                _pick_first(parsed_dict, "note", "not", "aciklama", "description") or ""
            ).strip()
            raw_cat = _pick_first(parsed_dict, "category", "kategori")
            category = tr_lower(str(raw_cat).strip()) if raw_cat else infer_category(
                f"{merchant} {raw_note}"
            )
            date_str = normalize_date_str(
                _pick_first(parsed_dict, "date", "tarih", "receipt_date")
            )
            return {
                "ok": True,
                "date": date_str,
                "amount": amount,
                "currency": currency,
                "merchant": merchant,
                "category": category or "genel",
                "note": raw_note,
                "source": "receipt",
                "raw": parsed_dict,
            }

    if fallback_text:
        text_parsed = parse_expense_text(fallback_text)
        if text_parsed is not None:
            return {
                "ok": True,
                **text_parsed,
                "source": "receipt_fallback" if raw is not None else "text",
                "raw": parsed_dict if parsed_dict is not None else raw,
            }

    return {
        "ok": False,
        "date": date_cls.today().isoformat(),
        "amount": None,
        "currency": "TRY",
        "merchant": "",
        "category": "genel",
        "note": fallback_text,
        "source": "receipt",
        "raw": parsed_dict if parsed_dict is not None else raw,
        "error": "Dekont veya metin içinden geçerli bir harcama tutarı çıkarılamadı.",
    }
