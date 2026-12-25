"""Sistem durumu ve özet istatistik ucu: GET /api/stats."""

from __future__ import annotations

import asyncio
import platform
from typing import Any

from fastapi import APIRouter, Depends

from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["stats"])


async def collect_stats(state: AppState) -> dict[str, Any]:
    """PC CPU/RAM/GPU + son nabız + aktif görevler bilgisini toplar."""
    system_info: dict[str, Any]
    try:
        from windows_control.system_stats import get_system_stats  # type: ignore

        system_info = await asyncio.to_thread(get_system_stats)
    except Exception as exc:
        system_info = {
            "platform": platform.platform(),
            "cpu_percent": None,
            "ram_percent": None,
            "gpu": None,
            "fallback": True,
            "error": str(exc),
        }

    latest_hr = state.get_latest_heart_rate()
    active_tasks = state.orchestrator.list_active() if state.orchestrator else []
    recent_tasks = state.orchestrator.list_recent(limit=10) if state.orchestrator else []

    return {
        "ok": True,
        "app": state.config.app_name,
        "version": state.config.version,
        "uptime_seconds": state.uptime_seconds(),
        "system": system_info,
        "latest_heart_rate": latest_hr,
        "active_tasks": active_tasks,
        "recent_tasks": recent_tasks,
        "modules": state.modules_summary(),
        "ws_clients": state.event_bus.subscriber_count,
    }


@router.get("/stats")
async def get_stats(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    """PC CPU/RAM/GPU, son Watch8 nabız kaydı ve aktif görevleri döndürür."""
    return await collect_stats(state)
