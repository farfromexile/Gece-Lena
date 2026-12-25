"""İki katmanlı hafıza (Aktif Gerçekler + Obsidian FTS5 arama) uçları."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.models.schemas import FactCreateRequest, OpinionChangeRequest
from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["memory"])


@router.post("/facts")
async def set_fact_endpoint(
    payload: FactCreateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    if state.active_facts is None:
        raise HTTPException(
            status_code=503,
            detail="memory.active_facts modülü kullanılamıyor.",
        )
    fact = state.active_facts.set_fact(
        subject=payload.subject,
        key=payload.key,
        value=str(payload.value) if not isinstance(payload.value, str) else payload.value,
        source=payload.source,
        confidence=payload.confidence,
        reason=payload.reason,
    )
    await state.event_bus.publish("memory.fact_set", fact, source="api")
    return {"ok": True, "fact": fact}


@router.post("/opinion-change")
async def opinion_change_endpoint(
    payload: OpinionChangeRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    if state.active_facts is None:
        raise HTTPException(
            status_code=503,
            detail="memory.active_facts modülü kullanılamıyor.",
        )
    val = (
        payload.new_value
        if isinstance(payload.new_value, str)
        else str(payload.new_value)
    )
    result = state.active_facts.apply_opinion_change(
        subject=payload.subject,
        key=payload.key,
        new_value=val,
        reason=payload.reason,
        source=payload.source,
    )
    await state.event_bus.publish("memory.opinion_changed", result, source="api")
    return {"ok": True, "change": result}


@router.get("/facts")
async def get_facts_endpoint(
    subject: str | None = Query(default=None),
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    if state.active_facts is None:
        raise HTTPException(
            status_code=503,
            detail="memory.active_facts modülü kullanılamıyor.",
        )
    facts = state.active_facts.get_active_facts(subject=subject)
    return {"ok": True, "count": len(facts), "facts": facts}


@router.get("/history")
async def get_fact_history_endpoint(
    subject: str = Query(..., min_length=1),
    key: str = Query(..., min_length=1),
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    if state.active_facts is None:
        raise HTTPException(
            status_code=503,
            detail="memory.active_facts modülü kullanılamıyor.",
        )
    history = state.active_facts.get_history(subject=subject, key=key)
    return {"ok": True, "count": len(history), "history": history}


@router.get("/search")
async def search_memory_endpoint(
    q: str = Query(..., min_length=1, description="Aranacak metin"),
    limit: int = Query(default=10, ge=1, le=50),
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    notes: list[dict[str, Any]] = []
    if state.obsidian_sync is not None:
        try:
            notes = state.obsidian_sync.search_notes(query=q, limit=limit)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Not araması hatası: {exc}") from exc

    active_matches: list[dict[str, Any]] = []
    if state.active_facts is not None:
        q_lower = q.lower()
        for fact in state.active_facts.get_active_facts():
            hay = f"{fact.get('subject', '')} {fact.get('key', '')} {fact.get('value', '')}".lower()
            if q_lower in hay:
                active_matches.append(fact)

    return {
        "ok": True,
        "query": q,
        "active_facts": active_matches[:limit],
        "notes": notes,
    }


@router.post("/obsidian/sync")
async def sync_obsidian_endpoint(
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """Obsidian kasasını salt-okunur tarayıp SQLite FTS5 indeksini günceller."""
    if state.obsidian_sync is None:
        raise HTTPException(
            status_code=503,
            detail="memory.obsidian_sync modülü kullanılamıyor.",
        )
    if state.config.obsidian_vault_path is None:
        return {
            "ok": False,
            "vault_path": "",
            "indexed": 0,
            "skipped": 0,
            "total": 0,
            "error": "OBSIDIAN_VAULT_PATH tanımlı değil.",
        }

    result = await asyncio.to_thread(state.obsidian_sync.sync_once)
    if not isinstance(result, dict):
        result = {"ok": True, "vault_path": str(state.config.obsidian_vault_path)}

    response = {
        "ok": bool(result.get("ok", True)),
        "vault_path": str(result.get("vault_path") or state.config.obsidian_vault_path),
        "indexed": int(result.get("indexed", 0)),
        "skipped": int(result.get("skipped", 0)),
        "total": int(result.get("total", result.get("indexed", 0) + result.get("skipped", 0))),
    }
    if result.get("error"):
        response["error"] = str(result["error"])

    await state.event_bus.publish("memory.obsidian_synced", response, source="api")
    return response
