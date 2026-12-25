"""Arka plan görev orkestratörü (Leon AI yaklaşımı)."""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from backend.event_bus import EventBus

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class TaskRecord:
    task_id: str
    kind: str
    title: str
    status: str = "queued"  # queued | running | completed | failed
    created_at: str = field(default_factory=_now_iso)
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "kind": self.kind,
            "title": self.title,
            "status": self.status,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "error": self.error,
            "meta": self.meta,
        }


class Orchestrator:
    """Sınırlı eşzamanlılıkla arka plan görevlerini yöneten kuyruk."""

    def __init__(self, event_bus: EventBus, max_concurrent: int = 4) -> None:
        self.event_bus = event_bus
        self._semaphore = asyncio.Semaphore(max(1, max_concurrent))
        self._tasks: dict[str, TaskRecord] = {}
        self._bg_refs: set[asyncio.Task[Any]] = set()
        self._running = False

    async def start(self) -> None:
        self._running = True
        await self.event_bus.publish("orchestrator.started", {"status": "ready"})

    async def stop(self) -> None:
        self._running = False
        pending = list(self._bg_refs)
        for task in pending:
            if not task.done():
                task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        self._bg_refs.clear()

    def submit(
        self,
        kind: str,
        title: str,
        coro_factory: Callable[[], Awaitable[Any]],
        meta: dict[str, Any] | None = None,
    ) -> TaskRecord:
        """Yeni bir arka plan görevi kuyruğa ekler ve hemen TaskRecord döndürür."""
        task_id = uuid.uuid4().hex[:12]
        record = TaskRecord(
            task_id=task_id,
            kind=kind,
            title=title,
            status="queued",
            meta=meta or {},
        )
        self._tasks[task_id] = record

        async def _runner() -> None:
            async with self._semaphore:
                record.status = "running"
                record.started_at = _now_iso()
                await self.event_bus.publish("task.started", record.to_dict(), source="orchestrator")
                try:
                    await coro_factory()
                    record.status = "completed"
                    record.completed_at = _now_iso()
                    await self.event_bus.publish(
                        "task.completed", record.to_dict(), source="orchestrator"
                    )
                except asyncio.CancelledError:
                    record.status = "failed"
                    record.error = "cancelled"
                    record.completed_at = _now_iso()
                    raise
                except Exception as exc:
                    record.status = "failed"
                    record.error = str(exc)
                    record.completed_at = _now_iso()
                    logger.exception("Arka plan görevi başarısız (%s): %s", task_id, exc)
                    await self.event_bus.publish(
                        "task.failed", record.to_dict(), source="orchestrator"
                    )

        bg_task = asyncio.create_task(_runner(), name=f"gece-lena-{kind}-{task_id}")
        self._bg_refs.add(bg_task)
        bg_task.add_done_callback(self._bg_refs.discard)
        return record

    def list_active(self) -> list[dict[str, Any]]:
        return [
            t.to_dict()
            for t in self._tasks.values()
            if t.status in {"queued", "running"}
        ]

    def list_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        items = list(self._tasks.values())
        items.sort(key=lambda r: r.created_at, reverse=True)
        return [t.to_dict() for t in items[: max(1, limit)]]
