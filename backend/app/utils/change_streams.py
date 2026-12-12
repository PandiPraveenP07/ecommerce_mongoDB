"""Real-time MongoDB Change Streams listener + WebSocket connection manager."""

import asyncio
import logging
from typing import Any, Dict, Set

from fastapi import WebSocket
from pymongo.errors import OperationFailure, PyMongoError

from app.config.database import DatabaseManager
from app.models.common import utc_now

logger = logging.getLogger("stylehub.changestreams")


class NotificationBroadcaster:
    """Tracks active WebSocket connections per user_id and pushes real-time events."""

    def __init__(self) -> None:
        self._connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(user_id, set()).add(websocket)

    def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        sockets = self._connections.get(user_id)
        if sockets and websocket in sockets:
            sockets.discard(websocket)
            if not sockets:
                self._connections.pop(user_id, None)

    async def push_to_user(self, user_id: str, payload: Dict[str, Any]) -> None:
        sockets = list(self._connections.get(user_id, set()))
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(user_id, ws)


broadcaster = NotificationBroadcaster()


async def watch_order_changes(db_mgr: DatabaseManager, stop_event: asyncio.Event) -> None:
    """
    Background Change Streams watcher on `orders`.
    Emits real-time notifications when order status changes on replica-set/Atlas clusters.
    """
    if not db_mgr.supports_change_streams:
        logger.info("Change streams disabled (cluster is standalone or test override).")
        return

    pipeline = [{"$match": {"operationType": {"$in": ["insert", "update", "replace"]}}}]
    while not stop_event.is_set():
        try:
            async with db_mgr.db["orders"].watch(
                pipeline, full_document="updateLookup"
            ) as stream:
                async for change in stream:
                    if stop_event.is_set():
                        break
                    doc = change.get("fullDocument")
                    if not doc:
                        continue
                    user_id = str(doc.get("user_id"))
                    order_number = doc.get("order_number", "")
                    status = doc.get("status", "updated")
                    event_payload = {
                        "event": "order_change",
                        "operation": change.get("operationType"),
                        "order_id": str(doc.get("_id")),
                        "order_number": order_number,
                        "status": status,
                        "timestamp": utc_now().isoformat(),
                    }
                    await broadcaster.push_to_user(user_id, event_payload)
        except OperationFailure as exc:
            logger.warning("Change stream operation error: %s", exc)
            break
        except PyMongoError as exc:
            logger.warning("Change stream transient error: %s", exc)
            await asyncio.sleep(3)
        except asyncio.CancelledError:
            break
