"""Product reviews CRUD routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user
from app.models.common import validate_object_id
from app.schemas.review_return import ReviewCreate, ReviewResponse, ReviewUpdate
from app.services.review_return_service import ReviewReturnService

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.get("/product/{product_id}", response_model=List[ReviewResponse])
async def list_product_reviews(
    product_id: str, db: AsyncDatabase = Depends(get_database)
) -> List[Dict[str, Any]]:
    return await ReviewReturnService(db).list_product_reviews(validate_object_id(product_id))


@router.post("", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
async def create_review(
    payload: ReviewCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await ReviewReturnService(db).create_review(current_user, payload)


@router.patch("/{review_id}", response_model=ReviewResponse)
async def update_review(
    review_id: str,
    payload: ReviewUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await ReviewReturnService(db).update_review(
        validate_object_id(review_id), current_user, payload
    )


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(
    review_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> None:
    await ReviewReturnService(db).delete_review(validate_object_id(review_id), current_user)
