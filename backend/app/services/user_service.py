"""Customer profile and address book service."""

from typing import Any, Dict, List
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ForbiddenError, NotFoundError
from app.models.common import GeoPoint, utc_now
from app.repositories.user_repository import AddressRepository, UserRepository
from app.schemas.user import AddressCreate, AddressUpdate, UserUpdate


class UserService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.users = UserRepository(db)
        self.addresses = AddressRepository(db)

    async def update_profile(self, user_id: ObjectId, payload: UserUpdate) -> Dict[str, Any]:
        updates = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None}
        updates["updated_at"] = utc_now()
        updated = await self.users.update_by_id(user_id, {"$set": updates})
        if not updated:
            raise NotFoundError("User not found")
        return updated

    async def list_customers(self, limit: int = 50) -> List[Dict[str, Any]]:
        return await self.users.find_many({"role": "customer"}, limit=limit)

    async def list_addresses(self, user_id: ObjectId) -> List[Dict[str, Any]]:
        return await self.addresses.list_for_user(user_id)

    async def create_address(self, user_id: ObjectId, payload: AddressCreate) -> Dict[str, Any]:
        if payload.is_default:
            await self.addresses.clear_default_for_user(user_id)
        data = payload.model_dump(exclude={"lat", "lng"})
        location = (
            GeoPoint.from_lat_lng(payload.lat, payload.lng).model_dump()
            if payload.lat is not None and payload.lng is not None
            else GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump()
        )
        doc = {
            **data,
            "user_id": user_id,
            "location": location,
            "created_at": utc_now(),
        }
        return await self.addresses.insert_one(doc)

    async def update_address(
        self, user_id: ObjectId, address_id: ObjectId, payload: AddressUpdate
    ) -> Dict[str, Any]:
        existing = await self.addresses.find_by_id(address_id)
        if not existing:
            raise NotFoundError("Address not found")
        if existing["user_id"] != user_id:
            raise ForbiddenError("Cannot modify another user's address")

        updates = payload.model_dump(exclude_unset=True, exclude={"lat", "lng"})
        if payload.lat is not None and payload.lng is not None:
            updates["location"] = GeoPoint.from_lat_lng(payload.lat, payload.lng).model_dump()
        if updates.get("is_default"):
            await self.addresses.clear_default_for_user(user_id)
        updates["updated_at"] = utc_now()
        updated = await self.addresses.update_by_id(address_id, {"$set": updates})
        if not updated:
            raise NotFoundError("Address not found")
        return updated

    async def delete_address(self, user_id: ObjectId, address_id: ObjectId) -> bool:
        existing = await self.addresses.find_by_id(address_id)
        if not existing:
            raise NotFoundError("Address not found")
        if existing["user_id"] != user_id:
            raise ForbiddenError("Cannot delete another user's address")
        return await self.addresses.delete_by_id(address_id)
