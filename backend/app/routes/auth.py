"""Authentication & OTP routes."""

from typing import Any, Dict
from fastapi import APIRouter, Depends
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user
from app.schemas.auth import (
    LoginRequest,
    OTPRequest,
    OTPVerifyRequest,
    PasswordResetConfirmRequest,
    RegisterRequest,
    TokenResponse,
    UserPublic,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(
    payload: RegisterRequest, db: AsyncDatabase = Depends(get_database)
) -> Dict[str, Any]:
    return await AuthService(db).register(payload)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest, db: AsyncDatabase = Depends(get_database)
) -> Dict[str, Any]:
    return await AuthService(db).login(payload)


@router.post("/otp/request")
async def request_otp(
    payload: OTPRequest, db: AsyncDatabase = Depends(get_database)
) -> Dict[str, Any]:
    return await AuthService(db).request_otp(payload)


@router.post("/otp/verify", response_model=TokenResponse)
async def verify_otp(
    payload: OTPVerifyRequest, db: AsyncDatabase = Depends(get_database)
) -> Dict[str, Any]:
    return await AuthService(db).verify_otp(payload)


@router.post("/password-reset")
async def reset_password(
    payload: PasswordResetConfirmRequest, db: AsyncDatabase = Depends(get_database)
) -> Dict[str, str]:
    return await AuthService(db).reset_password_with_otp(payload)


@router.get("/me", response_model=UserPublic)
async def get_me(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return current_user
