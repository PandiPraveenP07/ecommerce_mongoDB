"""Notifications & real-time WebSocket change-stream push routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user
from app.models.common import validate_object_id
from app.schemas.engagement import NotificationResponse
from app.services.engagement_service import EngagementService
from app.utils.change_streams import broadcaster

router = APIRouter(tags=["Notifications"])


@router.get("/notifications", response_model=List[NotificationResponse])
async def list_notifications(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await EngagementService(db).list_notifications(current_user["_id"])


@router.patch("/notifications/{notification_id}/read", response_model=NotificationResponse)
async def mark_notification_read(
    notification_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await EngagementService(db).mark_notification_read(
        validate_object_id(notification_id), current_user["_id"]
    )


@router.post("/notifications/read-all")
async def mark_all_notifications_read(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, int]:
    modified = await EngagementService(db).mark_all_notifications_read(current_user["_id"])
    return {"marked_read": modified}


@router.websocket("/ws/notifications/{user_id}")
async def notifications_websocket(websocket: WebSocket, user_id: str) -> None:
    await broadcaster.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        broadcaster.disconnect(user_id, websocket)
