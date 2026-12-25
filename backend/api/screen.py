"""Ekran görüntüsü yakalama ve Gemini ile analiz uçları."""

from __future__ import annotations

import asyncio
import base64
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from backend.models.schemas import ScreenAnalyzeRequest
from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["screen"])


async def _capture(
    fmt: str,
    quality: int,
    max_width: int | None,
) -> tuple[bytes, str]:
    from windows_control.screenshot import capture_screen  # type: ignore

    return await asyncio.to_thread(capture_screen, fmt, quality, max_width)


@router.get("/capture")
async def capture_endpoint(
    format: Literal["jpeg", "jpg", "png", "webp"] = Query(default="jpeg"),
    quality: int = Query(default=80, ge=10, le=100),
    max_width: int | None = Query(default=1920, ge=320, le=7680),
    raw: bool = Query(default=False, description="True ise ham görsel baytı döner"),
    state: AppState = Depends(get_app_state),
) -> Any:
    try:
        image_bytes, mime_type = await _capture(format, quality, max_width)
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"windows_control.screenshot modülü kullanılamıyor: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Ekran görüntüsü alınamadı: {exc}",
        ) from exc

    await state.event_bus.publish(
        "screen.captured",
        {"mime_type": mime_type, "size_bytes": len(image_bytes), "raw": raw},
        source="api",
    )

    if raw:
        return Response(content=image_bytes, media_type=mime_type)

    return {
        "ok": True,
        "format": format,
        "mime_type": mime_type,
        "size_bytes": len(image_bytes),
        "image_base64": base64.b64encode(image_bytes).decode("ascii"),
    }


@router.post("/analyze")
async def analyze_endpoint(
    payload: ScreenAnalyzeRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    if payload.image_base64:
        try:
            image_bytes = base64.b64decode(payload.image_base64)
            mime_type = payload.mime_type
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Geçersiz base64 görsel: {exc}") from exc
    else:
        try:
            image_bytes, mime_type = await _capture(
                payload.format, payload.quality, payload.max_width
            )
        except Exception as exc:
            raise HTTPException(
                status_code=500, detail=f"Ekran görüntüsü alınamadı: {exc}"
            ) from exc

    gemini = state.gemini
    if gemini is None:
        return {
            "ok": False,
            "configured": False,
            "mime_type": mime_type,
            "size_bytes": len(image_bytes),
            "error": "Gemini istemcisi yüklü değil.",
        }

    try:
        try:
            analysis = await asyncio.to_thread(
                gemini.describe_screenshot, image_bytes, payload.question
            )
        except TypeError:
            analysis = await asyncio.to_thread(gemini.describe_screenshot, image_bytes)
    except Exception as exc:
        analysis = {"ok": False, "error": str(exc)}

    await state.event_bus.publish(
        "screen.analyzed",
        {"question": payload.question, "size_bytes": len(image_bytes)},
        source="api",
    )
    return {
        "ok": bool(analysis.get("ok", True)) if isinstance(analysis, dict) else True,
        "mime_type": mime_type,
        "size_bytes": len(image_bytes),
        "question": payload.question,
        "analysis": analysis,
    }
