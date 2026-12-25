"""Galaxy Watch8 Classic nabız uçları."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from backend.models.schemas import HeartRateRequest
from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["health"])


@router.post("/heart-rate")
async def post_heart_rate(
    payload: HeartRateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """Watch8 Classic'ten gelen dakikalık nabız kaydını SQLite'a ekler."""
    source_device = payload.source_device or state.config.health_default_source
    record = state.record_heart_rate(
        bpm=payload.bpm,
        source_device=source_device,
        recorded_at=payload.recorded_at,
    )
    await state.event_bus.publish("health.heart_rate", record, source=source_device)
    return {"ok": True, "record": record}


@router.get("/heart-rate/latest")
async def get_latest_heart_rate(
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """En son kaydedilen nabız değerini döndürür."""
    record = state.get_latest_heart_rate()
    return {"ok": True, "latest": record}
