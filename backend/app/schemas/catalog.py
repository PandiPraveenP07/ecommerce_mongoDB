"""Catalog schemas: Categories, Brands, Products, Inventory."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.models.common import MongoBaseModel, PyObjectId


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    slug: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    parent_id: Optional[PyObjectId] = None
    image_url: Optional[str] = None
    is_active: bool = True


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    parent_id: Optional[PyObjectId] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None


class CategoryResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    name: str
    slug: str
    description: Optional[str] = None
    parent_id: Optional[PyObjectId] = None
    image_url: Optional[str] = None
    is_active: bool = True
    created_at: datetime


class BrandCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    slug: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    logo_url: Optional[str] = None
    country: Optional[str] = Field(default=None, max_length=80)
    is_active: bool = True


class BrandUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    logo_url: Optional[str] = None
    country: Optional[str] = Field(default=None, max_length=80)
    is_active: Optional[bool] = None


class BrandResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    name: str
    slug: str
    description: Optional[str] = None
    logo_url: Optional[str] = None
    country: Optional[str] = None
    is_active: bool = True
    created_at: datetime


class ProductCreate(BaseModel):
    seller_id: Optional[PyObjectId] = None
    category_id: PyObjectId
    brand_id: PyObjectId
    sku: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    slug: Optional[str] = Field(default=None, max_length=220)
    description: str = Field(default="", max_length=4000)
    price: float = Field(..., ge=0)
    compare_at_price: Optional[float] = Field(default=None, ge=0)
    tags: List[str] = Field(default_factory=list)
    attributes: Dict[str, Any] = Field(default_factory=dict)
    images: List[str] = Field(default_factory=list)
    initial_stock: int = Field(default=25, ge=0)
    warehouse_location: str = Field(default="BLR-HUB-01", max_length=80)
    edition_type: str = Field(default="standard", max_length=40)
    edition_number: Optional[str] = Field(default=None, max_length=60)
    authenticity_certificate: Optional[str] = Field(default=None, max_length=120)
    is_auction: bool = False
    is_active: bool = True


class ProductUpdate(BaseModel):
    category_id: Optional[PyObjectId] = None
    brand_id: Optional[PyObjectId] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=4000)
    price: Optional[float] = Field(default=None, ge=0)
    compare_at_price: Optional[float] = Field(default=None, ge=0)
    tags: Optional[List[str]] = None
    attributes: Optional[Dict[str, Any]] = None
    images: Optional[List[str]] = None
    edition_type: Optional[str] = Field(default=None, max_length=40)
    edition_number: Optional[str] = Field(default=None, max_length=60)
    authenticity_certificate: Optional[str] = Field(default=None, max_length=120)
    is_active: Optional[bool] = None


class ProductResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    seller_id: PyObjectId
    category_id: PyObjectId
    brand_id: PyObjectId
    sku: str
    name: str
    slug: str
    description: str = ""
    price: float
    compare_at_price: Optional[float] = None
    tags: List[str] = Field(default_factory=list)
    attributes: Dict[str, Any] = Field(default_factory=dict)
    images: List[str] = Field(default_factory=list)
    rating_avg: float = 0.0
    rating_count: int = 0
    available_qty: Optional[int] = None
    edition_type: str = "standard"
    edition_number: Optional[str] = None
    authenticity_certificate: Optional[str] = None
    is_auction: bool = False
    is_active: bool = True
    created_at: datetime
    updated_at: Optional[datetime] = None


class CursorProductPage(BaseModel):
    items: List[ProductResponse]
    next_cursor: Optional[str] = None
    has_more: bool = False
    total_estimate: Optional[int] = None


class InventoryUpdate(BaseModel):
    available_qty: Optional[int] = Field(default=None, ge=0)
    reorder_level: Optional[int] = Field(default=None, ge=0)
    warehouse_location: Optional[str] = Field(default=None, max_length=80)
    restock_delta: Optional[int] = Field(default=None, ge=1)


class InventoryResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    product_id: PyObjectId
    seller_id: PyObjectId
    sku: str
    available_qty: int
    reserved_qty: int
    reorder_level: int = 10
    warehouse_location: str = "BLR-HUB-01"
    updated_at: datetime
