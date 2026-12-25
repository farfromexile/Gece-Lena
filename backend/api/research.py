"""Arka plan araştırma kuyruğu ve rapor uçları: POST/GET /api/research."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Depends, Query

from backend.models.schemas import ResearchCreateRequest
from backend.models.state import AppState, get_app_state

router = APIRouter(tags=["research"])


async def _run_research_job(
    state: AppState,
    report_id: int,
    topic: str,
    context: str | None = None,
) -> None:
    query = f"{topic}\nEk bağlam: {context}" if context else topic
    state.update_research_report(report_id=report_id, status="running")

    gemini = state.gemini
    if gemini is None:
        state.update_research_report(
            report_id=report_id,
            status="unconfigured",
            summary="Gemini araştırma istemcisi yüklü değil.",
            content="",
        )
        return

    try:
        result = await asyncio.to_thread(gemini.run_research, query)
    except Exception as exc:
        state.update_research_report(
            report_id=report_id,
            status="failed",
            summary=f"Araştırma hatası: {exc}",
            content="",
        )
        await state.event_bus.publish(
            "research.failed",
            {"report_id": report_id, "topic": topic, "error": str(exc)},
            source="research",
        )
        return

    if isinstance(result, dict):
        is_configured = result.get("configured", True)
        ok = result.get("ok", True)
        summary = str(result.get("summary") or result.get("message") or result.get("error") or "")
        content = str(
            result.get("content")
            or result.get("report")
            or result.get("text")
            or json.dumps(result, ensure_ascii=False, indent=2)
        )
        if not is_configured:
            status = "unconfigured"
        elif ok:
            status = "completed"
        else:
            status = "failed"
    else:
        status = "completed"
        summary = str(result)[:300]
        content = str(result)

    updated = state.update_research_report(
        report_id=report_id,
        status=status,
        summary=summary,
        content=content,
    )
    await state.event_bus.publish(
        "research.updated",
        {"report_id": report_id, "topic": topic, "status": status, "report": updated},
        source="research",
    )


@router.post("")
async def create_research(
    payload: ResearchCreateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    """Araştırma konusunu research_reports tablosuna yazar ve arka plan kuyruğuna ekler."""
    report = state.create_research_report(topic=payload.topic, status="queued")
    report_id = int(report["id"])

    task = state.orchestrator.submit(
        kind="research",
        title=f"Araştırma: {payload.topic}",
        coro_factory=lambda: _run_research_job(
            state=state,
            report_id=report_id,
            topic=payload.topic,
            context=payload.context,
        ),
        meta={"report_id": report_id, "topic": payload.topic},
    )

    await state.event_bus.publish(
        "research.queued",
        {"report_id": report_id, "task_id": task.task_id, "topic": payload.topic},
        source="api",
    )
    return {
        "ok": True,
        "report": report,
        "task": task.to_dict(),
    }


@router.get("")
async def list_research(
    limit: int = Query(default=50, ge=1, le=200),
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    reports = state.list_research_reports(limit=limit)
    return {"ok": True, "count": len(reports), "reports": reports}
