"""Registro en memoria de eventos operativos del backend y del controlador."""

from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Deque, List, Optional

from app.schemas import EventItem


class EventStore:
    """Almacena los últimos eventos de operación y conectividad."""

    def __init__(self, maxlen: int = 200) -> None:
        self._events: Deque[EventItem] = deque(maxlen=maxlen)
        self._counter = 0
        self._lock = Lock()

    def add(
        self,
        level: str,
        source: str,
        message: str,
        resource: Optional[str] = None,
    ) -> EventItem:
        with self._lock:
            self._counter += 1
            item = EventItem(
                id=self._counter,
                level=level.upper(),
                source=source,
                message=message,
                resource=resource,
                timestamp=datetime.now(timezone.utc),
            )
            self._events.appendleft(item)
            return item

    def list_events(self, limit: int = 50) -> List[EventItem]:
        with self._lock:
            return list(self._events)[:limit]


event_store = EventStore()
