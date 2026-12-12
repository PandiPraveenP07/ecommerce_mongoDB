"""Authentication and OTP service."""

from datetime import timedelta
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
from app.utils.security import (
    create_access_token,
    generate_otp,
    hash_otp,
    hash_password,
    slugify,
    verify_password,
)


class AuthService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.sellers = SellerRepository(db)
        self.delivery_agents = DeliveryAgentRepository(db)
        self.otps = OTPRecordRepository(db)
        self.loyalty = LoyaltyTransactionRepository(db)

    async def register(self, payload: RegisterRequest) -> Dict[str, Any]:
        email = payload.email.lower()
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
            "is_verified": True,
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

        token = create_access_token(str(user_id), payload.role)
        return {"access_token": token, "token_type": "bearer", "user": created_user}

    async def login(self, payload: LoginRequest) -> Dict[str, Any]:
        user = await self.users.find_by_email(payload.email)
        if not user or not verify_password(payload.password, user["password_hash"]):
            raise DomainError("Invalid email or password", status_code=401)
        if not user.get("is_active", True):
            raise DomainError("Account is disabled", status_code=403)
        token = create_access_token(str(user["_id"]), user["role"])
        return {"access_token": token, "token_type": "bearer", "user": user}

    async def reset_password_with_otp(self, payload: PasswordResetConfirmRequest) -> Dict[str, str]:
        record = await self.otps.find_valid(payload.email, "password_reset")
        if not record:
            raise DomainError("Password reset OTP expired or not found", status_code=400)
        if record["code_hash"] != hash_otp(payload.code):
            raise DomainError("Invalid OTP code", status_code=400)
        await self.otps.delete_by_id(record["_id"])
        user = await self.users.find_by_email(payload.email)
        if not user:
            raise NotFoundError("User not found")
        await self.users.update_by_id(
            user["_id"],
            {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": utc_now()}},
        )
        return {"message": "Password updated successfully"}

    async def request_otp(self, payload: OTPRequest) -> Dict[str, Any]:
        user = await self.users.find_by_email(payload.email)
        if not user:
            raise NotFoundError("No user found for that email")
        settings = get_settings()
        code = generate_otp(6)
        expires_at = utc_now() + timedelta(seconds=settings.OTP_EXPIRE_SECONDS)
        await self.otps.upsert_otp(payload.email, payload.purpose, hash_otp(code), expires_at)
        # In production this dispatches via email/SMS provider; returned in dev for testability
        response: Dict[str, Any] = {
            "message": "OTP generated with TTL expiry",
            "expires_in_seconds": settings.OTP_EXPIRE_SECONDS,
        }
        if settings.APP_ENV != "production":
            response["dev_otp"] = code
        return response

    async def verify_otp(self, payload: OTPVerifyRequest) -> Dict[str, Any]:
        record = await self.otps.find_valid(payload.email, payload.purpose)
        if not record:
            raise DomainError("OTP expired or not found", status_code=400)
        if record["code_hash"] != hash_otp(payload.code):
            await self.otps.collection.update_one({"_id": record["_id"]}, {"$inc": {"attempts": 1}})
            raise DomainError("Invalid OTP code", status_code=400)
        await self.otps.delete_by_id(record["_id"])

        user = await self.users.find_by_email(payload.email)
        if not user:
            raise NotFoundError("User not found")
        if payload.purpose == "verify_email":
            user = await self.users.update_by_id(
                user["_id"], {"$set": {"is_verified": True, "updated_at": utc_now()}}
            ) or user
        token = create_access_token(str(user["_id"]), user["role"])
        return {"access_token": token, "token_type": "bearer", "user": user}

    async def reset_password_with_otp(self, payload: PasswordResetConfirmRequest) -> Dict[str, str]:
        record = await self.otps.find_valid(payload.email, "password_reset")
        if not record:
            raise DomainError("Password reset OTP expired or not found", status_code=400)
        if record["code_hash"] != hash_otp(payload.code):
            raise DomainError("Invalid OTP code", status_code=400)
        await self.otps.delete_by_id(record["_id"])
        user = await self.users.find_by_email(payload.email)
        if not user:
            raise NotFoundError("User not found")
        await self.users.update_by_id(
            user["_id"],
            {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": utc_now()}},
        )
        return {"message": "Password updated successfully"}
