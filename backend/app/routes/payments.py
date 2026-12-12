"""Payments routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user, require_roles
from app.models.common import validate_object_id
from app.schemas.order_payment import PaymentResponse, PaymentUpdateStatus
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.get("", response_model=List[PaymentResponse])
async def list_payments(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await PaymentService(db).list_payments(current_user)


@router.get("/order/{order_id}", response_model=PaymentResponse)
async def get_payment_by_order(
    order_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await PaymentService(db).get_by_order(validate_object_id(order_id), current_user)


@router.patch("/{payment_id}/status", response_model=PaymentResponse)
async def update_payment_status(
    payment_id: str,
    payload: PaymentUpdateStatus,
    _: Dict[str, Any] = Depends(require_roles("admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await PaymentService(db).update_payment_status(validate_object_id(payment_id), payload)
