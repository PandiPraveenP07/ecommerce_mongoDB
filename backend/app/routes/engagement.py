"""Personalization & engagement routes: recommendations, recently viewed, search history, loyalty."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user
from app.schemas.catalog import ProductResponse
from app.schemas.engagement import LoyaltyTransactionResponse, SearchHistoryResponse
from app.services.engagement_service import EngagementService

router = APIRouter(prefix="/engagement", tags=["Engagement & Loyalty"])


@router.get("/recommendations", response_model=List[ProductResponse])
async def get_recommendations(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await EngagementService(db).get_recommendations(current_user["_id"])


@router.get("/recently-viewed", response_model=List[ProductResponse])
async def list_recently_viewed(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await EngagementService(db).list_recently_viewed(current_user["_id"])


@router.get("/search-history", response_model=List[SearchHistoryResponse])
async def list_search_history(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await EngagementService(db).list_search_history(current_user["_id"])


@router.get("/loyalty", response_model=List[LoyaltyTransactionResponse])
async def list_loyalty_transactions(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await EngagementService(db).list_loyalty_transactions(current_user["_id"])
