"""Common MongoDB/BSON types and Pydantic v2 base models."""

from datetime import datetime, timezone
from typing import Annotated, Any, List, Literal

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def validate_object_id(value: Any) -> ObjectId:
    """Validate and coerce a 24-char hex string or ObjectId into bson.ObjectId."""
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str) and ObjectId.is_valid(value):
        return ObjectId(value)
    raise ValueError(f"Invalid BSON ObjectId: {value!r}")


class _ObjectIdPydanticAnnotation:
    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source_type: Any, _handler: Any
    ) -> core_schema.CoreSchema:
        def validate_from_any(val: Any) -> ObjectId:
            return validate_object_id(val)

        from_any_schema = core_schema.no_info_plain_validator_function(validate_from_any)
        return core_schema.json_or_python_schema(
            json_schema=from_any_schema,
            python_schema=from_any_schema,
            serialization=core_schema.plain_serializer_function_ser_schema(
                lambda x: str(x),
                return_schema=core_schema.str_schema(),
                when_used="json",
            ),
        )

    @classmethod
    def __get_pydantic_json_schema__(
        cls, _core_schema: core_schema.CoreSchema, _handler: Any
    ) -> JsonSchemaValue:
        return {"type": "string", "example": "65f1a2b3c4d5e6f7a8b9c0d1"}


PyObjectId = Annotated[ObjectId, _ObjectIdPydanticAnnotation]


class MongoBaseModel(BaseModel):
    """Base model configured for BSON ObjectId and _id aliasing."""

    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        str_strip_whitespace=True,
    )


class GeoPoint(BaseModel):
    """GeoJSON Point compatible with MongoDB 2dsphere indexes ([longitude, latitude])."""

    type: Literal["Point"] = "Point"
    coordinates: List[float] = Field(
        ...,
        min_length=2,
        max_length=2,
        description="[longitude, latitude]",
    )

    @classmethod
    def from_lat_lng(cls, lat: float, lng: float) -> "GeoPoint":
        return cls(type="Point", coordinates=[lng, lat])
