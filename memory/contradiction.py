"""Türkçe fikir/tercih değişikliği algılama yardımcısı (kural tabanlı + opsiyonel LLM)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Any, Callable

from .active_facts import ActiveFactsStore


def tr_lower(text: str) -> str:
    """Türkçe I/İ harflerini doğru küçülten yardımcı."""
    return text.replace("İ", "i").replace("I", "ı").lower()


@dataclass
class OpinionChangeCandidate:
    """Algılanan fikir veya tercih değişikliği adayı."""

    detected: bool
    subject: str | None = None
    key: str | None = None
    old_value: str | None = None
    new_value: str | None = None
    reason: str | None = None
    confidence: float = 0.0
    pattern: str | None = None
    method: str = "rule"
    matched_fact: dict[str, Any] | None = None
    source_text: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_KEYWORD_SUBJECT_MAP: list[tuple[tuple[str, ...], str, str]] = [
    (("kahve", "espresso", "latte", "americano", "filtre", "cappuccino", "mocha"), "tercihler", "kahve"),
    (("çay", "cay", "bitki çayı", "yeşil çay"), "tercihler", "icecek"),
    (("sigara", "tütün", "tutun", "puro", "vape"), "tercihler", "sigara"),
    (("ışık", "isik", "ampul", "led", "tuya", "parlaklık", "renk"), "oda_tasarimi", "aydinlatma"),
    (("masa", "koltuk", "sandalye", "dolap", "raf", "oda", "yerleşim"), "oda_tasarimi", "yerlesim"),
    (("monitör", "monitor", "ekran", "klavye", "mouse", "fare", "kulaklık", "mikrofon"), "sistem_ekipmanlari", "ekipman"),
    (("gpu", "cpu", "ram", "ssd", "ekran kartı"), "sistem_ekipmanlari", "donanim"),
    (("editör", "editor", "ide", "vscode", "tema", "dil", "framework"), "projeler", "arac"),
    (("model", "llm", "gemini", "chatgpt", "whisper"), "projeler", "ai_model"),
    (("müzik", "muzik", "spotify", "şarkı", "playlist"), "tercihler", "muzik"),
]

_REASON_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bçünkü\s+(.+?)[.!?]?$", re.IGNORECASE | re.UNICODE),
    re.compile(r"\bnedeniyle\s+(.+?)[.!?]?$", re.IGNORECASE | re.UNICODE),
    re.compile(r"\byüzünden\s+(.+?)[.!?]?$", re.IGNORECASE | re.UNICODE),
    re.compile(r"\bsebep[:\s]+(.+?)[.!?]?$", re.IGNORECASE | re.UNICODE),
]

_RULE_PATTERNS: list[tuple[str, float, re.Pattern[str]]] = [
    (
        "artik_x_degil_y",
        0.92,
        re.compile(
            r"\bartık\s+(?P<old>.+?)\s+değil[,;:\s]+(?:bunun\s+yerine\s+|artık\s+)?(?P<new>.+?)(?:\s+çünkü\s+.*|[.!?])?$",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "x_degil_artik_y",
        0.90,
        re.compile(
            r"(?P<old>.+?)\s+değil[,;:\s]+artık\s+(?P<new>.+?)(?:\s+çünkü\s+.*|[.!?])?$",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "x_yerine_y",
        0.88,
        re.compile(
            r"(?P<old>.+?)\s+yerine\s+(?:artık\s+)?(?P<new>.+?)(?:\s+(?:kullanıyorum|istiyorum|tercih\s+ediyorum|olsun|yapalım|seçiyorum|içiyorum|alıyorum))?(?:\s+çünkü\s+.*|[.!?])?$",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "x_biraktim_y",
        0.86,
        re.compile(
            r"(?P<old>.+?)\s+bırak(?:tım|ıyorum)[,;:\s]+(?:artık\s+)?(?P<new>.+?)(?:\s+çünkü\s+.*|[.!?])?$",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "fikrimi_degistirdim",
        0.85,
        re.compile(
            r"(?:fikrimi|kararımı|tercihimi|düşüncemi)\s+değiştirdim[,;:\s]+(?:artık\s+)?(?P<new>.+?)(?:\s+çünkü\s+.*|[.!?])?$",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "bundan_sonra_y",
        0.78,
        re.compile(
            r"\bbundan\s+sonra\s+(?P<new>.+?)(?:\s+çünkü\s+.*|[.!?])?$",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "artik_y",
        0.72,
        re.compile(
            r"\bartık\s+(?P<new>.+?)\s+(?:kullanıyorum|istiyorum|tercih\s+ediyorum|içiyorum|alıyorum|seviyorum|yapıyorum)(?:\s+çünkü\s+.*|[.!?])?$",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
]


def _extract_reason(text: str) -> str | None:
    for rx in _REASON_PATTERNS:
        m = rx.search(text)
        if m:
            reason = m.group(1).strip(" .,;:")
            if reason:
                return reason
    return None


def _clean_phrase(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip(" .,;:\"'")
    cleaned = re.sub(
        r"\s+(?:içiyorum|kullanıyorum|tercih\s+ediyorum|istiyorum|alıyorum|seçiyorum|seviyorum|yapıyorum|olsun)$",
        "",
        cleaned,
        flags=re.IGNORECASE | re.UNICODE,
    ).strip(" .,;:")
    return cleaned or None


def _infer_subject_key(text: str) -> tuple[str | None, str | None]:
    lowered = tr_lower(text)
    for keywords, subject, key in _KEYWORD_SUBJECT_MAP:
        if any(kw in lowered for kw in keywords):
            return subject, key
    return None, None


def _match_active_fact(
    active_facts: list[dict[str, Any]] | None,
    old_value: str | None,
    new_value: str | None,
    full_text: str,
) -> dict[str, Any] | None:
    if not active_facts:
        return None
    old_low = tr_lower(old_value) if old_value else ""
    text_low = tr_lower(full_text)
    inferred_subject, inferred_key = _infer_subject_key(full_text)

    if old_low:
        for fact in active_facts:
            val_low = tr_lower(str(fact.get("value", "")))
            if val_low and (old_low in val_low or val_low in old_low):
                return fact

    for fact in active_facts:
        key_low = tr_lower(str(fact.get("key", "")))
        subj_low = tr_lower(str(fact.get("subject", "")))
        if inferred_subject and inferred_key and subj_low == inferred_subject and key_low == inferred_key:
            return fact
        if key_low and key_low in text_low:
            return fact

    if new_value:
        new_low = tr_lower(new_value)
        for fact in active_facts:
            val_low = tr_lower(str(fact.get("value", "")))
            if val_low and val_low != new_low and val_low in text_low:
                return fact
    return None


def _parse_llm_json(raw: str) -> dict[str, Any] | None:
    if not raw:
        return None
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def detect_contradiction(
    text: str,
    active_facts: list[dict[str, Any]] | None = None,
    llm_callback: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """Metindeki Türkçe fikir/tercih değişikliğini algılar.

    Kural tabanlı kalıpları çalıştırır; ``llm_callback`` verilirse ve kural güveni
    düşükse opsiyonel olarak LLM değerlendirmesini de dener.
    """
    raw_text = (text or "").strip()
    if not raw_text:
        return OpinionChangeCandidate(detected=False, source_text="").to_dict()

    reason = _extract_reason(raw_text)
    inferred_subject, inferred_key = _infer_subject_key(raw_text)

    best: OpinionChangeCandidate | None = None
    for pattern_name, confidence, regex in _RULE_PATTERNS:
        match = regex.search(raw_text)
        if not match:
            continue
        groups = match.groupdict()
        old_val = _clean_phrase(groups.get("old"))
        new_val = _clean_phrase(groups.get("new"))
        if not new_val:
            continue
        matched = _match_active_fact(active_facts, old_val, new_val, raw_text)
        subj = matched["subject"] if matched else inferred_subject
        key = matched["key"] if matched else inferred_key
        if not old_val and matched:
            old_val = matched.get("value")
        candidate = OpinionChangeCandidate(
            detected=True,
            subject=subj,
            key=key,
            old_value=old_val,
            new_value=new_val,
            reason=reason,
            confidence=confidence,
            pattern=pattern_name,
            method="rule",
            matched_fact=matched,
            source_text=raw_text,
        )
        if best is None or candidate.confidence > best.confidence:
            best = candidate

    if best is not None and (best.confidence >= 0.8 or llm_callback is None):
        return best.to_dict()

    if llm_callback is not None:
        facts_json = json.dumps(active_facts or [], ensure_ascii=False)
        prompt = (
            "Aşağıdaki Türkçe mesajda bir fikir/tercih değişikliği olup olmadığını analiz et. "
            "Sadece JSON döndür: "
            '{"detected": bool, "subject": str|null, "key": str|null, '
            '"old_value": str|null, "new_value": str|null, "reason": str|null, "confidence": float}\n'
            f"Aktif gerçekler: {facts_json}\n"
            f"Mesaj: {raw_text}"
        )
        try:
            llm_raw = llm_callback(prompt)
            parsed = _parse_llm_json(llm_raw)
            if parsed and parsed.get("detected"):
                return OpinionChangeCandidate(
                    detected=True,
                    subject=parsed.get("subject") or (best.subject if best else inferred_subject),
                    key=parsed.get("key") or (best.key if best else inferred_key),
                    old_value=_clean_phrase(parsed.get("old_value")) or (best.old_value if best else None),
                    new_value=_clean_phrase(parsed.get("new_value")) or (best.new_value if best else None),
                    reason=parsed.get("reason") or reason,
                    confidence=max(0.0, min(1.0, float(parsed.get("confidence", 0.75)))),
                    pattern=best.pattern if best else "llm_semantic",
                    method="llm",
                    matched_fact=best.matched_fact if best else None,
                    source_text=raw_text,
                ).to_dict()
        except Exception:
            pass

    if best is not None:
        return best.to_dict()
    return OpinionChangeCandidate(detected=False, source_text=raw_text).to_dict()


class ContradictionDetector:
    """Fikir değişikliği algılama ve ActiveFactsStore'a otomatik uygulama sınıfı."""

    def __init__(self, llm_callback: Callable[[str], str] | None = None) -> None:
        self.llm_callback = llm_callback

    def detect(
        self,
        text: str,
        active_facts: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        return detect_contradiction(
            text=text,
            active_facts=active_facts,
            llm_callback=self.llm_callback,
        )

    def detect_and_apply(
        self,
        text: str,
        store: ActiveFactsStore,
        source: str = "user",
        default_subject: str = "genel",
        default_key: str = "tercih",
    ) -> dict[str, Any]:
        active = store.get_active_facts()
        detection = self.detect(text, active_facts=active)
        if not detection.get("detected") or not detection.get("new_value"):
            return {"applied": False, "detection": detection, "change": None}

        subject = detection.get("subject") or default_subject
        key = detection.get("key") or default_key
        change = store.apply_opinion_change(
            subject=subject,
            key=key,
            new_value=detection["new_value"],
            reason=detection.get("reason"),
            source=source,
            confidence=float(detection.get("confidence", 0.8)),
        )
        return {"applied": True, "detection": detection, "change": change}
