"""Reusable asynchronous MongoDB Atlas connection manager using PyMongo Async."""

import logging
from typing import Any, Optional

from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import CollectionInvalid, OperationFailure, PyMongoError

from app.config.settings import Settings, get_settings
from app.models.domain import COLLECTION_INDEXES, COLLECTION_NAMES, COLLECTION_VALIDATORS

logger = logging.getLogger("stylehub.database")


class DatabaseManager:
    """Manages AsyncMongoClient lifecycle, schema validation, and indexes for stylehub_db."""

    def __init__(self) -> None:
        self._client: Optional[AsyncMongoClient] = None
        self._db: Optional[AsyncDatabase] = None
        self._supports_transactions: bool = False
        self._supports_change_streams: bool = False

    @property
    def client(self) -> AsyncMongoClient:
        if self._client is None:
            raise RuntimeError("MongoDB client is not initialized. Call connect() first.")
        return self._client

    @property
    def db(self) -> AsyncDatabase:
        if self._db is None:
            raise RuntimeError("MongoDB database is not initialized. Call connect() first.")
        return self._db

    @property
    def supports_transactions(self) -> bool:
        return self._supports_transactions

    @property
    def supports_change_streams(self) -> bool:
        return self._supports_change_streams

    def set_database_override(self, db: Any, supports_transactions: bool = False) -> None:
        """Allow test harnesses to inject a mock or isolated AsyncDatabase."""
        self._db = db
        self._supports_transactions = supports_transactions
        self._supports_change_streams = False

    async def connect(self, settings: Optional[Settings] = None) -> None:
        """Initialize AsyncMongoClient and probe cluster capabilities."""
        cfg = settings or get_settings()
        self._client = AsyncMongoClient(
            cfg.MONGODB_URL,
            minPoolSize=cfg.MONGODB_MIN_POOL_SIZE,
            maxPoolSize=cfg.MONGODB_MAX_POOL_SIZE,
            serverSelectionTimeoutMS=cfg.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
            uuidRepresentation="standard",
        )
        self._db = self._client[cfg.DATABASE_NAME]

        try:
            await self._client.admin.command("ping")
            hello = await self._client.admin.command("hello")
            is_replset_or_mongos = bool(hello.get("setName") or hello.get("msg") == "isdbgrid")
            self._supports_transactions = is_replset_or_mongos
            self._supports_change_streams = is_replset_or_mongos
            logger.info(
                "Connected to MongoDB database '%s' (transactions=%s, change_streams=%s)",
                cfg.DATABASE_NAME,
                self._supports_transactions,
                self._supports_change_streams,
            )
        except PyMongoError as exc:
            logger.warning("MongoDB ping/hello check failed during startup: %s", exc)
            self._supports_transactions = False
            self._supports_change_streams = False

    async def close(self) -> None:
        """Close the AsyncMongoClient connection pool."""
        if self._client is not None:
            await self._client.close()
            self._client = None
            self._db = None
            logger.info("MongoDB connection closed.")

    async def ping(self) -> bool:
        """Verify database reachability."""
        if self._client is not None:
            await self._client.admin.command("ping")
            return True
        if self._db is not None:
            await self._db.command("ping")
            return True
        return False

    def get_collection(self, name: str) -> AsyncCollection:
        """Return an AsyncCollection handle for the named collection."""
        return self.db[name]

    async def ensure_collections_and_indexes(self) -> None:
        """Create all 21+ collections with $jsonSchema validators and required indexes."""
        existing = set(await self.db.list_collection_names())

        for name in COLLECTION_NAMES:
            validator = COLLECTION_VALIDATORS.get(name)
            if name not in existing:
                try:
                    kwargs: dict[str, Any] = {}
                    if validator:
                        kwargs = {
                            "validator": validator,
                            "validationLevel": "moderate",
                            "validationAction": "error",
                        }
                    await self.db.create_collection(name, **kwargs)
                except CollectionInvalid:
                    pass
                except OperationFailure as exc:
                    logger.warning("Could not create collection %s with validator: %s", name, exc)
            elif validator:
                try:
                    await self.db.command(
                        {
                            "collMod": name,
                            "validator": validator,
                            "validationLevel": "moderate",
                            "validationAction": "error",
                        }
                    )
                except OperationFailure as exc:
                    logger.debug("Skipping collMod for %s: %s", name, exc)

            indexes = COLLECTION_INDEXES.get(name)
            if indexes:
                try:
                    await self.db[name].create_indexes(indexes)
                except OperationFailure as exc:
                    logger.warning("Index creation warning for %s: %s", name, exc)


db_manager = DatabaseManager()


def get_database() -> AsyncDatabase:
    """FastAPI dependency returning the active stylehub_db AsyncDatabase."""
    return db_manager.db
