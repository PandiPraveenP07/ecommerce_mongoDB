"""Revenue & sales analytics routes powered by MongoDB aggregation pipelines."""

from typing import Any, Dict
from fastapi import APIRouter, Depends, Query
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import require_roles
from app.schemas.engagement import RevenueAnalyticsResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/revenue", response_model=RevenueAnalyticsResponse)
async def get_revenue_analytics(
    days: int = Query(default=30, ge=1, le=365),
    current_user: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await AnalyticsService(db).get_revenue_analytics(current_user, days=days)
