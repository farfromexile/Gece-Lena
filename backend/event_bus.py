"""Asenkron olay veriyolu (EventBus) — WebSocket ve dahili modüller için pub/sub."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventBus:
    """Bellek içi asenkron yayın/abonelik olay akışı."""

    def __init__(self, history_size: int = 100) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._history: deque[dict[str, Any]] = deque(maxlen=history_size)
        self._lock = asyncio.Lock()

    async def subscribe(self, max_queue_size: int = 100) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=max_queue_size)
        async with self._lock:
            self._subscribers.add(queue)
        return queue

    async def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        async with self._lock:
            self._subscribers.discard(queue)

    async def publish(
        self,
        event_type: str,
        payload: dict[str, Any] | None = None,
        source: str = "backend",
    ) -> dict[str, Any]:
        """Bir olayı tüm abonelere ve geçmiş tamponuna yayınlar."""
        event = {
            "type": event_type,
            "source": source,
            "timestamp": utc_now_iso(),
            "data": payload or {},
        }
        async with self._lock:
            self._history.append(event)
            subscribers = list(self._subscribers)

        for queue in subscribers:
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.debug("EventBus abonesi dolu, olay atlandı: %s", event_type)

        return event

    def recent_events(self, limit: int = 20) -> list[dict[str, Any]]:
        items = list(self._history)
        return items[-max(1, limit) :]

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)
