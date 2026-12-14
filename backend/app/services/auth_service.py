"""Authentication, strict OTP verification, and Gmail SMTP dispatch service."""

import hmac
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from pymongo.asynchronous.database import AsyncDatabase

from app.config.settings import get_settings
from app.middleware.error_handler import ConflictError, DomainError, NotFoundError
from app.models.common import GeoPoint, utc_now
from app.repositories.delivery_repository import DeliveryAgentRepository
from app.repositories.engagement_repository import LoyaltyTransactionRepository, OTPRecordRepository
from app.repositories.seller_repository import SellerRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    LoginRequest,
    OTPRequest,
    OTPVerifyRequest,
    PasswordResetConfirmRequest,
    RegisterRequest,
)
from app.utils.email_service import is_smtp_configured, send_otp_email
from app.utils.security import (
    create_access_token,
    generate_otp,
    hash_otp,
    hash_password,
    slugify,
    verify_password,
)


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


class AuthService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.sellers = SellerRepository(db)
        self.delivery_agents = DeliveryAgentRepository(db)
        self.otps = OTPRecordRepository(db)
        self.loyalty = LoyaltyTransactionRepository(db)

    async def _issue_and_send_otp(self, email: str, purpose: str) -> Dict[str, Any]:
        settings = get_settings()
        normalized_email = email.strip().lower()
        existing = await self.otps.find_valid(normalized_email, purpose)
        if existing and existing.get("created_at"):
            elapsed = (utc_now() - _as_utc(existing["created_at"])).total_seconds()
            if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
                wait_sec = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1
                raise DomainError(
                    f"Please wait {wait_sec}s before requesting another OTP.",
                    status_code=429,
                )

        code = generate_otp(6)
        expires_at = utc_now() + timedelta(seconds=settings.OTP_EXPIRE_SECONDS)
        await self.otps.upsert_otp(normalized_email, purpose, hash_otp(code), expires_at)

        try:
            email_sent, status_msg = await send_otp_email(
                normalized_email, code, purpose, settings.OTP_EXPIRE_SECONDS
            )
        except RuntimeError as exc:
            # Remove unsent OTP record so user can retry immediately
            rec = await self.otps.find_valid(normalized_email, purpose)
            if rec:
                await self.otps.delete_by_id(rec["_id"])
            raise DomainError(str(exc), status_code=502) from exc

        resp: Dict[str, Any] = {
            "message": status_msg,
            "email_sent": email_sent,
            "smtp_configured": is_smtp_configured(),
            "expires_in_seconds": settings.OTP_EXPIRE_SECONDS,
            "cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
        }
        # Only expose dev_otp locally when SMTP is NOT configured
        if not email_sent and settings.APP_ENV != "production":
            resp["dev_otp"] = code
        return resp

    async def _consume_valid_otp(self, email: str, purpose: str, raw_code: str) -> None:
        settings = get_settings()
        normalized_email = email.strip().lower()
        code = raw_code.strip()
        if not code.isdigit():
            raise DomainError("OTP code must contain digits only", status_code=400)

        record = await self.otps.find_valid(normalized_email, purpose)
        if not record:
            raise DomainError("OTP expired or not found. Please request a new code.", status_code=400)

        attempts = int(record.get("attempts", 0))
        max_attempts = settings.OTP_MAX_ATTEMPTS
        if attempts >= max_attempts:
            await self.otps.delete_by_id(record["_id"])
            raise DomainError("Maximum OTP attempts exceeded. Please request a new OTP.", status_code=429)

        expected_hash = record["code_hash"]
        provided_hash = hash_otp(code)
        if not hmac.compare_digest(expected_hash, provided_hash):
            new_attempts = attempts + 1
            if new_attempts >= max_attempts:
                await self.otps.delete_by_id(record["_id"])
                raise DomainError(
                    "Too many incorrect OTP attempts. Code invalidated; request a new OTP.",
                    status_code=429,
                )
            await self.otps.collection.update_one(
                {"_id": record["_id"]}, {"$inc": {"attempts": 1}}
            )
            remaining = max_attempts - new_attempts
            raise DomainError(
                f"Invalid OTP code ({remaining} attempt{'s' if remaining != 1 else ''} remaining)",
                status_code=400,
            )

        # Single-use atomic delete so the same OTP cannot be replayed
        deleted = await self.otps.collection.delete_one(
            {"_id": record["_id"], "code_hash": expected_hash}
        )
        if deleted.deleted_count == 0:
            raise DomainError("OTP has already been used", status_code=400)

    async def register(self, payload: RegisterRequest) -> Dict[str, Any]:
        email = payload.email.strip().lower()
        if await self.users.find_by_email(email):
            raise ConflictError("An account with this email already exists.")

        now = utc_now()
        welcome_points = 100
        user_doc: Dict[str, Any] = {
            "email": email,
            "password_hash": hash_password(payload.password),
            "full_name": payload.full_name,
            "phone": payload.phone,
            "role": payload.role,
            "loyalty_points": welcome_points,
            "is_active": True,
            "is_verified": False,
            "created_at": now,
            "updated_at": now,
        }
        created_user = await self.users.insert_one(user_doc)
        user_id = created_user["_id"]

        await self.loyalty.insert_one(
            {
                "user_id": user_id,
                "order_id": None,
                "points_delta": welcome_points,
                "balance_after": welcome_points,
                "type": "bonus",
                "description": "STYLEHUB welcome bonus",
                "created_at": now,
            }
        )

        if payload.role == "seller":
            store_name = payload.store_name or f"{payload.full_name}'s Store"
            await self.sellers.insert_one(
                {
                    "user_id": user_id,
                    "store_name": store_name,
                    "slug": slugify(f"{store_name}-{str(user_id)[-4:]}"),
                    "description": "Verified STYLEHUB Fashion & Lifestyle Partner",
                    "gst_number": None,
                    "commission_rate": 10.0,
                    "rating_avg": 5.0,
                    "is_verified": True,
                    "created_at": now,
                }
            )
        elif payload.role == "delivery_agent":
            await self.delivery_agents.insert_one(
                {
                    "user_id": user_id,
                    "vehicle_type": payload.vehicle_type or "bike",
                    "vehicle_number": None,
                    "current_location": GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump(),
                    "is_available": True,
                    "active_deliveries_count": 0,
                    "rating_avg": 5.0,
                    "created_at": now,
                }
            )

        try:
            otp_info = await self._issue_and_send_otp(email, "verify_email")
        except Exception:
            await self.loyalty.collection.delete_many({"user_id": user_id})
            await self.sellers.collection.delete_many({"user_id": user_id})
            await self.delivery_agents.collection.delete_many({"user_id": user_id})
            await self.users.delete_by_id(user_id)
            raise

        token = create_access_token(str(user_id), payload.role)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": created_user,
            "verification_required": True,
            "email_sent": otp_info["email_sent"],
            "dev_otp": otp_info.get("dev_otp"),
            "expires_in_seconds": otp_info["expires_in_seconds"],
        }

    async def login(self, payload: LoginRequest) -> Dict[str, Any]:
        user = await self.users.find_by_email(payload.email.strip().lower())
        if not user or not verify_password(payload.password, user["password_hash"]):
            raise DomainError("Invalid email or password", status_code=401)
        if not user.get("is_active", True):
            raise DomainError("Account is disabled", status_code=403)
        token = create_access_token(str(user["_id"]), user["role"])
        return {"access_token": token, "token_type": "bearer", "user": user}

    async def reset_password_with_otp(self, payload: PasswordResetConfirmRequest) -> Dict[str, str]:
        email = payload.email.strip().lower()
        await self._consume_valid_otp(email, "password_reset", payload.code)
        user = await self.users.find_by_email(email)
        if not user:
            raise NotFoundError("User not found")
        await self.users.update_by_id(
            user["_id"],
            {
                "$set": {
                    "password_hash": hash_password(payload.new_password),
                    "is_verified": True,
                    "updated_at": utc_now(),
                }
            },
        )
        return {"message": "Password updated successfully"}

    async def request_otp(self, payload: OTPRequest) -> Dict[str, Any]:
        email = payload.email.strip().lower()
        user = await self.users.find_by_email(email)
        if not user:
            raise NotFoundError("No user found for that email")
        return await self._issue_and_send_otp(email, payload.purpose)

    async def verify_otp(self, payload: OTPVerifyRequest) -> Dict[str, Any]:
        email = payload.email.strip().lower()
        await self._consume_valid_otp(email, payload.purpose, payload.code)

        user = await self.users.find_by_email(email)
        if not user:
            raise NotFoundError("User not found")
        if payload.purpose in ("verify_email", "login") and not user.get("is_verified", False):
            user = (
                await self.users.update_by_id(
                    user["_id"], {"$set": {"is_verified": True, "updated_at": utc_now()}}
                )
                or user
            )
        token = create_access_token(str(user["_id"]), user["role"])
        return {"access_token": token, "token_type": "bearer", "user": user}
