"""Customer profile and address book service with address geocoding."""

import logging
from typing import Any, Dict, List, Optional
from bson import ObjectId
import httpx
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ForbiddenError, NotFoundError
from app.models.common import GeoPoint, utc_now
from app.repositories.user_repository import AddressRepository, UserRepository
from app.schemas.user import AddressCreate, AddressUpdate, UserUpdate

logger = logging.getLogger("stylehub.geocode")


async def geocode_address(
    line1: str, city: str, state: str, postal_code: str, country: str
) -> Optional[Dict[str, Any]]:
    """Best-effort geocoding via OpenStreetMap Nominatim; returns GeoJSON Point or None."""
    queries = [
        f"{line1}, {city}, {state} {postal_code}, {country}",
        f"{city}, {state} {postal_code}, {country}",
        f"{city}, {country}",
    ]
    headers = {"User-Agent": "STYLEHUB-Ecommerce/2.0"}
    try:
        async with httpx.AsyncClient(timeout=4.0, headers=headers) as client:
            for q in queries:
                res = await client.get(
                    "https://nominatim.openstreetmap.org/search",
                    params={"q": q, "format": "json", "limit": 1},
                )
                if res.status_code == 200:
                    data = res.json()
                    if data:
                        lat = float(data[0]["lat"])
                        lng = float(data[0]["lon"])
                        return GeoPoint.from_lat_lng(lat, lng).model_dump()
    except Exception as exc:
        logger.debug("Geocoding fallback for '%s, %s': %s", city, country, exc)
    return None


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
        if payload.lat is not None and payload.lng is not None:
            location = GeoPoint.from_lat_lng(payload.lat, payload.lng).model_dump()
        else:
            location = await geocode_address(
                payload.line1, payload.city, payload.state, payload.postal_code, payload.country
            ) or GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump()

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
