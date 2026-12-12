"""Customer profile & address schemas."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from app.models.common import GeoPoint, MongoBaseModel, PyObjectId


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=24)


class AddressCreate(BaseModel):
    label: str = Field(default="Home", max_length=40)
    recipient_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=6, max_length=24)
    line1: str = Field(..., min_length=3, max_length=200)
    line2: Optional[str] = Field(default=None, max_length=200)
    city: str = Field(..., min_length=2, max_length=80)
    state: str = Field(..., min_length=2, max_length=80)
    postal_code: str = Field(..., min_length=3, max_length=20)
    country: str = Field(default="India", min_length=2, max_length=60)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    is_default: bool = False


class AddressUpdate(BaseModel):
    label: Optional[str] = Field(default=None, max_length=40)
    recipient_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, min_length=6, max_length=24)
    line1: Optional[str] = Field(default=None, min_length=3, max_length=200)
    line2: Optional[str] = Field(default=None, max_length=200)
    city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    state: Optional[str] = Field(default=None, min_length=2, max_length=80)
    postal_code: Optional[str] = Field(default=None, min_length=3, max_length=20)
    country: Optional[str] = Field(default=None, min_length=2, max_length=60)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    is_default: Optional[bool] = None


class AddressResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    user_id: PyObjectId
    label: str
    recipient_name: str
    phone: str
    line1: str
    line2: Optional[str] = None
    city: str
    state: str
    postal_code: str
    country: str
    location: Optional[GeoPoint] = None
    is_default: bool = False
    created_at: Optional[datetime] = None
