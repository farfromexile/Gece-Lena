"""Harcama ve dekont uçları: POST /api/expenses, GET /api/expenses/summary."""

from __future__ import annotations

import asyncio
import base64
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["expenses"])


def _parse_text_fallback(text: str) -> dict[str, Any]:
    """memory.receipt_parser mevcut değilse hızlı Türkçe harcama çıkarımı."""
    try:
        from memory.receipt_parser import parse_expense_text  # type: ignore

        parsed = parse_expense_text(text)
        if isinstance(parsed, dict) and parsed.get("amount"):
            return parsed
    except Exception:
        pass

    amount_match = re.search(
        r"(\d+(?:[.,]\d{1,2})?)\s*(tl|try|₺|usd|\$|eur|€)?",
        text,
        flags=re.IGNORECASE,
    )
    if not amount_match:
        return {}
    raw_amount = amount_match.group(1).replace(",", ".")
    raw_cur = (amount_match.group(2) or "TRY").upper()
    cur_map = {"TL": "TRY", "₺": "TRY", "$": "USD", "€": "EUR"}
    currency = cur_map.get(raw_cur, raw_cur)

    merchant = text.strip()[:80]
    lower = text.lower()
    category = "genel"
    for cat, keywords in {
        "yeme-icme": ("kahve", "yemek", "restoran", "kafe", "market", "migros", "bim", "a101"),
        "ulasim": ("taksi", "benzin", "otobus", "metro", "uber", "akbil"),
        "teknoloji": ("yazılım", "abonelik", "sunucu", "domain", "steam", "oyun"),
    }.items():
        if any(k in lower for k in keywords):
            category = cat
            break

    return {
        "amount": float(raw_amount),
        "currency": currency,
        "merchant": merchant,
        "category": category,
        "note": text.strip(),
    }


def _save_receipt_file(state: AppState, raw_bytes: bytes, ext: str) -> Path:
    state.config.receipts_dir.mkdir(parents=True, exist_ok=True)
    safe_ext = ext.lstrip(".").lower() or "bin"
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.{safe_ext}"
    path = state.config.receipts_dir / filename
    path.write_bytes(raw_bytes)
    return path


def _mime_to_ext(mime_type: str) -> str:
    return {
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "application/pdf": "pdf",
    }.get(mime_type.lower(), "bin")


async def _extract_from_receipt(
    state: AppState,
    file_bytes: bytes,
    mime_type: str,
) -> dict[str, Any]:
    if state.gemini is None:
        return {}
    try:
        parsed = await asyncio.to_thread(
            state.gemini.parse_receipt_image, file_bytes, mime_type
        )
    except Exception:
        return {}

    try:
        from memory.receipt_parser import normalize_receipt_data  # type: ignore

        return normalize_receipt_data(parsed)
    except Exception:
        return parsed if isinstance(parsed, dict) else {}


@router.post("")
async def add_expense_endpoint(
    request: Request,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """Metin, yapılandırılmış JSON veya dekont görseli/PDF ile harcama kaydeder."""
    if state.expense_tracker is None:
        raise HTTPException(
            status_code=503,
            detail="memory.expense_tracker modülü kullanılamıyor.",
        )

    content_type = request.headers.get("content-type", "").lower()
    data: dict[str, Any] = {}
    receipt_bytes: bytes | None = None
    receipt_mime = "image/jpeg"

    if "multipart/form-data" in content_type:
        try:
            form = await request.form()
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Multipart form verisi okunamadı (python-multipart gerekli): {exc}",
            ) from exc

        for field_name in ("text", "amount", "merchant", "category", "currency", "date", "note"):
            if field_name in form and form[field_name] not in (None, ""):
                data[field_name] = str(form[field_name])

        upload = form.get("file") or form.get("receipt")
        if upload is not None and hasattr(upload, "read"):
            receipt_bytes = await upload.read()
            receipt_mime = getattr(upload, "content_type", None) or "image/jpeg"
            data["source"] = "receipt"
    else:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Geçersiz JSON gövdesi: {exc}") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="İstek gövdesi JSON nesnesi olmalıdır.")
        data = dict(body)
        if data.get("image_base64"):
            try:
                receipt_bytes = base64.b64decode(str(data["image_base64"]))
                receipt_mime = str(data.get("mime_type") or "image/jpeg")
                data["source"] = "receipt"
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Geçersiz base64 dekont: {exc}") from exc

    receipt_path: str | None = None
    if receipt_bytes:
        max_bytes = state.config.max_upload_mb * 1024 * 1024
        if len(receipt_bytes) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Dosya boyutu limiti aşıldı ({state.config.max_upload_mb} MB).",
            )
        saved = _save_receipt_file(state, receipt_bytes, _mime_to_ext(receipt_mime))
        receipt_path = str(saved)
        if not data.get("amount"):
            extracted = await _extract_from_receipt(state, receipt_bytes, receipt_mime)
            for k, v in extracted.items():
                if v not in (None, "") and not data.get(k):
                    data[k] = v

    if not data.get("amount") and data.get("text"):
        parsed_text = _parse_text_fallback(str(data["text"]))
        for k, v in parsed_text.items():
            if v not in (None, "") and not data.get(k):
                data[k] = v

    if data.get("amount") is None:
        raise HTTPException(
            status_code=422,
            detail="Harcama tutarı çıkarılamadı. 'amount', 'text' veya geçerli bir dekont gönderin.",
        )

    try:
        amount = float(str(data["amount"]).replace(",", "."))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Geçersiz tutar: {data['amount']}") from exc

    merchant = str(data.get("merchant") or data.get("text") or "Bilinmeyen").strip()[:120]
    category = str(data.get("category") or "genel").strip()
    currency = str(data.get("currency") or "TRY").strip().upper()
    date_val = str(data["date"]).strip() if data.get("date") else None
    note = str(data.get("note") or data.get("text") or "").strip()
    source = str(data.get("source") or ("receipt" if receipt_path else "text")).strip()

    expense = state.expense_tracker.add_expense(
        amount=amount,
        merchant=merchant,
        category=category,
        currency=currency,
        date=date_val,
        note=note,
        source=source,
        receipt_path=receipt_path,
    )
    await state.event_bus.publish("expense.added", expense, source="api")
    return {"ok": True, "expense": expense}


@router.get("/summary")
async def get_expense_summary(
    period: str = Query(default="month"),
    year: int | None = Query(default=None),
    month: int | None = Query(default=None, ge=1, le=12),
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    if state.expense_tracker is None:
        raise HTTPException(
            status_code=503,
            detail="memory.expense_tracker modülü kullanılamıyor.",
        )
    summary = state.expense_tracker.get_summary(period=period, year=year, month=month)
    return {"ok": True, "summary": summary}


@router.get("")
async def list_expenses_endpoint(
    limit: int = Query(default=50, ge=1, le=500),
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    if state.expense_tracker is None:
        raise HTTPException(
            status_code=503,
            detail="memory.expense_tracker modülü kullanılamıyor.",
        )
    items = state.expense_tracker.list_expenses(limit=limit)
    return {"ok": True, "count": len(items), "expenses": items}
