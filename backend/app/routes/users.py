"""Customer profile & addresses CRUD routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user, require_roles
from app.models.common import validate_object_id
from app.schemas.auth import UserPublic
from app.schemas.user import AddressCreate, AddressResponse, AddressUpdate, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Customers & Addresses"])


@router.patch("/me", response_model=UserPublic)
async def update_my_profile(
    payload: UserUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await UserService(db).update_profile(current_user["_id"], payload)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_account(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> None:
    """Google Play Store data-deletion compliance endpoint."""
    uid = current_user["_id"]
    await db["carts"].delete_many({"user_id": uid})
    await db["wishlists"].delete_many({"user_id": uid})
    await db["addresses"].delete_many({"user_id": uid})
    await db["notifications"].delete_many({"user_id": uid})
    await db["search_history"].delete_many({"user_id": uid})
    await db["recently_viewed"].delete_many({"user_id": uid})
    await db["users"].delete_one({"_id": uid})


@router.get("/customers", response_model=List[UserPublic])
async def list_customers(
    _: Dict[str, Any] = Depends(require_roles("admin")),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await UserService(db).list_customers()


@router.get("/addresses", response_model=List[AddressResponse])
async def list_addresses(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await UserService(db).list_addresses(current_user["_id"])


@router.post("/addresses", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
async def create_address(
    payload: AddressCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await UserService(db).create_address(current_user["_id"], payload)


@router.patch("/addresses/{address_id}", response_model=AddressResponse)
async def update_address(
    address_id: str,
    payload: AddressUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await UserService(db).update_address(
        current_user["_id"], validate_object_id(address_id), payload
    )


@router.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_address(
    address_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> None:
    await UserService(db).delete_address(current_user["_id"], validate_object_id(address_id))
