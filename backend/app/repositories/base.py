"""Generic async MongoDB repository base class using PyMongo Async."""

from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase


class BaseRepository:
    """Shared async CRUD helpers for a single MongoDB collection."""

    collection_name: str = ""

    def __init__(self, db: AsyncDatabase) -> None:
        self.db = db
        self.collection: AsyncCollection = db[self.collection_name]

    async def find_by_id(
        self, oid: ObjectId, session: Optional[AsyncClientSession] = None
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"_id": oid}, session=session)

    async def find_one(
        self, filter_query: Dict[str, Any], session: Optional[AsyncClientSession] = None
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one(filter_query, session=session)

    async def find_many(
        self,
        filter_query: Dict[str, Any],
        sort: Optional[List[tuple[str, int]]] = None,
        skip: int = 0,
        limit: int = 50,
        session: Optional[AsyncClientSession] = None,
    ) -> List[Dict[str, Any]]:
        cursor = self.collection.find(filter_query, session=session)
        if sort:
            cursor = cursor.sort(sort)
        if skip:
            cursor = cursor.skip(skip)
        if limit:
            cursor = cursor.limit(limit)
        return await cursor.to_list(length=limit)

    async def count(
        self, filter_query: Dict[str, Any], session: Optional[AsyncClientSession] = None
    ) -> int:
        return await self.collection.count_documents(filter_query, session=session)

    async def insert_one(
        self, doc: Dict[str, Any], session: Optional[AsyncClientSession] = None
    ) -> Dict[str, Any]:
        res = await self.collection.insert_one(doc, session=session)
        doc["_id"] = res.inserted_id
        return doc

    async def update_by_id(
        self,
        oid: ObjectId,
        update_doc: Dict[str, Any],
        session: Optional[AsyncClientSession] = None,
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one_and_update(
            {"_id": oid},
            update_doc,
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    async def delete_by_id(
        self, oid: ObjectId, session: Optional[AsyncClientSession] = None
    ) -> bool:
        res = await self.collection.delete_one({"_id": oid}, session=session)
        return res.deleted_count > 0
