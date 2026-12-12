"""Sales and revenue analytics service powered by MongoDB aggregation pipelines."""

from typing import Any, Dict, Optional
from pymongo.asynchronous.database import AsyncDatabase

from app.repositories.order_payment_repository import OrderRepository
from app.repositories.seller_repository import SellerRepository


class AnalyticsService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.orders = OrderRepository(db)
        self.sellers = SellerRepository(db)

    async def get_revenue_analytics(
        self, actor: Dict[str, Any], days: int = 30
    ) -> Dict[str, Any]:
        seller_id: Optional[Any] = None
        if actor["role"] == "seller":
            seller = await self.sellers.find_by_user_id(actor["_id"])
            if seller:
                seller_id = seller["_id"]
        return await self.orders.revenue_analytics(days=days, seller_id=seller_id)
