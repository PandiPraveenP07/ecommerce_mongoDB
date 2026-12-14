"""Authentication & OTP schemas."""

from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field

from app.models.common import MongoBaseModel, PyObjectId


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=24)
    role: Literal["customer", "seller", "delivery_agent"] = "customer"
    store_name: Optional[str] = Field(default=None, max_length=120)
    vehicle_type: Optional[Literal["bike", "scooter", "van", "car", "cycle"]] = "bike"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class OTPRequest(BaseModel):
    email: EmailStr
    purpose: Literal["login", "verify_email", "password_reset"] = "login"


class OTPVerifyRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=8)
    purpose: Literal["login", "verify_email", "password_reset"] = "login"


class PasswordResetConfirmRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=8)
    new_password: str = Field(..., min_length=6, max_length=128)


class UserPublic(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    email: EmailStr
    full_name: str
    phone: Optional[str] = None
    role: Literal["customer", "seller", "delivery_agent", "admin"]
    loyalty_points: int = 0
    is_active: bool = True
    is_verified: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic
    verification_required: bool = False
    email_sent: bool = False
    dev_otp: Optional[str] = None
    expires_in_seconds: Optional[int] = None
