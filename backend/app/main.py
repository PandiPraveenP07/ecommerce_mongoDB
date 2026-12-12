"""FastAPI application entrypoint for STYLEHUB E-Commerce (MongoDB + PyMongo Async)."""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.database import db_manager
from app.config.settings import get_settings
from app.middleware.error_handler import register_exception_handlers
from app.middleware.logging_middleware import RequestContextMiddleware
from app.routes import (
    analytics,
    auctions,
    auth,
    brands,
    carts,
    categories,
    coupons,
    delivery,
    engagement,
    health,
    inventory,
    notifications,
    orders,
    payments,
    products,
    returns,
    reviews,
    sellers,
    users,
    wishlists,
)
from app.utils.change_streams import watch_order_changes


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    await db_manager.connect(settings)
    await db_manager.ensure_collections_and_indexes()

    stop_event = asyncio.Event()
    change_stream_task = asyncio.create_task(watch_order_changes(db_manager, stop_event))
    try:
        yield
    finally:
        stop_event.set()
        change_stream_task.cancel()
        await db_manager.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="2.0.0",
        description="STYLEHUB E-Commerce API powered by FastAPI & PyMongo Async (MongoDB Atlas)",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    prefix = settings.API_V1_PREFIX
    app.include_router(health.router)
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(users.router, prefix=prefix)
    app.include_router(sellers.router, prefix=prefix)
    app.include_router(delivery.router, prefix=prefix)
    app.include_router(categories.router, prefix=prefix)
    app.include_router(brands.router, prefix=prefix)
    app.include_router(products.router, prefix=prefix)
    app.include_router(inventory.router, prefix=prefix)
    app.include_router(carts.router, prefix=prefix)
    app.include_router(wishlists.router, prefix=prefix)
    app.include_router(orders.router, prefix=prefix)
    app.include_router(payments.router, prefix=prefix)
    app.include_router(coupons.router, prefix=prefix)
    app.include_router(reviews.router, prefix=prefix)
    app.include_router(returns.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)
    app.include_router(auctions.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(engagement.router, prefix=prefix)

    return app


app = create_app()
