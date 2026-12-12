"""Payments & Payment Gateway routes (initiate, verify, sandbox auth, fail, refund, webhook)."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, Request
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user, require_roles
from app.models.common import validate_object_id
from app.schemas.order_payment import (
    OrderResponse,
    PaymentFailRequest,
    PaymentInitiateRequest,
    PaymentInitiateResponse,
    PaymentRefundRequest,
    PaymentResponse,
    PaymentUpdateStatus,
    PaymentVerifyRequest,
)
from app.services.payment_gateway_service import PaymentGatewayService
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments & Gateway"])


@router.get("/gateway-config")
async def get_gateway_config(db: AsyncDatabase = Depends(get_database)) -> Dict[str, Any]:
    return PaymentGatewayService(db).gateway_status()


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


@router.post("/initiate", response_model=PaymentInitiateResponse)
async def initiate_payment(
    payload: PaymentInitiateRequest,
    current_user: Dict[str, Any] = Depends(require_roles("customer")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await PaymentGatewayService(db).initiate_payment(current_user, payload)


@router.post("/sandbox-authorize/{order_id}")
async def sandbox_authorize(
    order_id: str,
    current_user: Dict[str, Any] = Depends(require_roles("customer")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, str]:
    return await PaymentGatewayService(db).authorize_sandbox_payment(
        current_user, validate_object_id(order_id)
    )


@router.post("/verify", response_model=OrderResponse)
async def verify_payment(
    payload: PaymentVerifyRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await PaymentGatewayService(db).verify_and_capture(current_user, payload)


@router.post("/fail", response_model=OrderResponse)
async def fail_payment(
    payload: PaymentFailRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await PaymentGatewayService(db).fail_payment(
        current_user, payload.order_id, payload.reason or "Payment cancelled"
    )


@router.post("/{payment_id}/refund", response_model=PaymentResponse)
async def refund_payment(
    payment_id: str,
    payload: PaymentRefundRequest,
    _: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await PaymentGatewayService(db).process_refund(
        validate_object_id(payment_id), payload.amount, payload.reason or "Refund processed"
    )


@router.post("/webhook")
async def payment_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(default=None),
    stripe_signature: Optional[str] = Header(default=None),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    raw = await request.body()
    return await PaymentGatewayService(db).handle_webhook(raw, x_razorpay_signature, stripe_signature)


@router.patch("/{payment_id}/status", response_model=PaymentResponse)
async def update_payment_status(
    payment_id: str,
    payload: PaymentUpdateStatus,
    _: Dict[str, Any] = Depends(require_roles("admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await PaymentService(db).update_payment_status(validate_object_id(payment_id), payload)
