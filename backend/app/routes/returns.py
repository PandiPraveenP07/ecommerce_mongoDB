"""Order returns CRUD routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user, require_roles
from app.models.common import validate_object_id
from app.schemas.review_return import ReturnCreate, ReturnResponse, ReturnUpdateStatus
from app.services.review_return_service import ReviewReturnService

router = APIRouter(prefix="/returns", tags=["Returns"])


@router.get("", response_model=List[ReturnResponse])
async def list_returns(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await ReviewReturnService(db).list_returns(current_user)


@router.post("", response_model=ReturnResponse, status_code=status.HTTP_201_CREATED)
async def create_return(
    payload: ReturnCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await ReviewReturnService(db).create_return(current_user["_id"], payload)


@router.patch("/{return_id}/status", response_model=ReturnResponse)
async def update_return_status(
    return_id: str,
    payload: ReturnUpdateStatus,
    _: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await ReviewReturnService(db).update_return_status(
        validate_object_id(return_id), payload
    )
