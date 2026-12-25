"""Gece Lena sohbet uçları: POST /api/chat ve GET /api/chat/history."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.chat_engine import ChatEngine
from backend.models.schemas import ChatMessageRequest
from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["chat"])


@router.post("")
async def chat_endpoint(
    payload: ChatMessageRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """Kullanıcı mesajını bağlam + otomatik araç çağrılarıyla işler ve yanıt döner."""
    engine = getattr(state, "chat_engine", None)
    if engine is None:
        engine = ChatEngine(state)
        state.chat_engine = engine

    result = await engine.handle_message(
        message=payload.message,
        speak_reply=payload.speak_reply,
        include_screen=payload.include_screen,
        source=payload.source,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Sohbet hatası."))
    return result


@router.get("/history")
async def chat_history_endpoint(
    limit: int = Query(default=50, ge=1, le=200),
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """Kaydedilmiş son sohbet mesajlarını kronolojik sırayla döndürür."""
    messages = state.list_chat_messages(limit=limit)
    return {"ok": True, "count": len(messages), "messages": messages}
