"""Async test harness with an accurate in-memory PyMongo Async database implementation."""

import copy
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
import pytest_asyncio
from bson import ObjectId
from httpx import ASGITransport, AsyncClient
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config.database import db_manager  # noqa: E402
from app.config.settings import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.models.domain import COLLECTION_INDEXES, COLLECTION_NAMES  # noqa: E402


def _normalize_dt(val: Any) -> Any:
    if isinstance(val, datetime) and val.tzinfo is None:
        return val.replace(tzinfo=timezone.utc)
    return val


def _get_nested(doc: Dict[str, Any], path: str) -> Any:
    parts = path.split(".")
    cur: Any = doc
    for p in parts:
        if isinstance(cur, list):
            return [_get_nested(item, ".".join(parts[parts.index(p):])) for item in cur if isinstance(item, dict)]
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            return None
    return cur


def _set_nested(doc: Dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    cur = doc
    for p in parts[:-1]:
        if p not in cur or not isinstance(cur[p], dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = value


def _match_condition(val: Any, cond: Any, full_doc: Optional[Dict[str, Any]] = None) -> bool:
    if isinstance(cond, dict):
        for op, expected in cond.items():
            if op == "$gte":
                if val is None or _normalize_dt(val) < _normalize_dt(expected):
                    return False
            elif op == "$gt":
                if val is None or _normalize_dt(val) <= _normalize_dt(expected):
                    return False
            elif op == "$lte":
                if val is None or _normalize_dt(val) > _normalize_dt(expected):
                    return False
            elif op == "$lt":
                if val is None or _normalize_dt(val) >= _normalize_dt(expected):
                    return False
            elif op == "$ne":
                if val == expected:
                    return False
            elif op == "$in":
                if isinstance(val, list):
                    if not any(v in expected for v in val):
                        return False
                elif val not in expected:
                    return False
            elif op == "$nin":
                if val in expected:
                    return False
            elif op == "$regex":
                flags = re.IGNORECASE if "i" in cond.get("$options", "") else 0
                if isinstance(val, list):
                    if not any(isinstance(v, str) and re.search(expected, v, flags) for v in val):
                        return False
                elif not isinstance(val, str) or not re.search(expected, val, flags):
                    return False
            elif op == "$options":
                continue
        return True
    if isinstance(val, list):
        return cond in val
    return val == cond


def _match_doc(doc: Dict[str, Any], query: Dict[str, Any]) -> bool:
    for key, cond in query.items():
        if key == "$and":
            if not all(_match_doc(doc, sub) for sub in cond):
                return False
        elif key == "$or":
            if not any(_match_doc(doc, sub) for sub in cond):
                return False
        elif key == "$text":
            terms = [t.lower() for t in cond.get("$search", "").split() if t.strip()]
            haystack = " ".join(
                [
                    str(doc.get("name", "")),
                    str(doc.get("description", "")),
                    str(doc.get("sku", "")),
                    " ".join(doc.get("tags", []) or []),
                ]
            ).lower()
            if not any(term in haystack for term in terms):
                return False
        elif key == "$expr":
            # Support {"$lt": ["$used_count", "$usage_limit"]}
            if "$lt" in cond:
                left_k, right_k = cond["$lt"]
                left_v = doc.get(left_k.lstrip("$"), 0) if isinstance(left_k, str) and left_k.startswith("$") else left_k
                right_v = doc.get(right_k.lstrip("$"), 0) if isinstance(right_k, str) and right_k.startswith("$") else right_k
                if not (left_v < right_v):
                    return False
        else:
            val = _get_nested(doc, key)
            if not _match_condition(val, cond, doc):
                return False
    return True


def _haversine_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class InMemoryCursor:
    def __init__(self, docs: List[Dict[str, Any]]) -> None:
        self._docs = docs
        self._sort_spec: Optional[List[tuple[str, int]]] = None
        self._skip = 0
        self._limit: Optional[int] = None

    def sort(self, spec: List[tuple[str, int]]) -> "InMemoryCursor":
        self._sort_spec = spec
        return self

    def skip(self, n: int) -> "InMemoryCursor":
        self._skip = n
        return self

    def limit(self, n: int) -> "InMemoryCursor":
        self._limit = n
        return self

    async def to_list(self, length: Optional[int] = None) -> List[Dict[str, Any]]:
        res = list(self._docs)
        if self._sort_spec:
            for field, direction in reversed(self._sort_spec):
                res.sort(
                    key=lambda d: (
                        _normalize_dt(_get_nested(d, field)) is None,
                        _normalize_dt(_get_nested(d, field)) or "",
                    ),
                    reverse=(direction < 0),
                )
        if self._skip:
            res = res[self._skip:]
        lim = self._limit if self._limit is not None else length
        if lim is not None:
            res = res[:lim]
        return [copy.deepcopy(d) for d in res]


class InMemoryResult:
    def __init__(self, inserted_id: Any = None, inserted_ids: Any = None, deleted_count: int = 0, modified_count: int = 0):
        self.inserted_id = inserted_id
        self.inserted_ids = inserted_ids or []
        self.deleted_count = deleted_count
        self.modified_count = modified_count


class InMemoryCollection:
    def __init__(self, db: "InMemoryDatabase", name: str) -> None:
        self.db = db
        self.name = name
        self.docs: List[Dict[str, Any]] = []
        self.indexes: List[Any] = []

    async def create_indexes(self, indexes: List[Any]) -> List[str]:
        self.indexes.extend(indexes)
        return [getattr(idx, "document", {}).get("name", "idx") for idx in indexes]

    def _check_unique(self, candidate: Dict[str, Any], ignore_id: Optional[ObjectId] = None) -> None:
        unique_fields_map = {
            "users": ["email"],
            "sellers": ["user_id", "slug"],
            "products": ["sku", "slug"],
            "categories": ["slug"],
            "brands": ["slug"],
            "coupons": ["code"],
            "orders": ["order_number"],
            "payments": ["order_id"],
            "shipments": ["order_id", "tracking_number"],
            "inventory": ["product_id", "sku"],
        }
        for field in unique_fields_map.get(self.name, []):
            val = candidate.get(field)
            if val is None:
                continue
            for existing in self.docs:
                if ignore_id and existing["_id"] == ignore_id:
                    continue
                if existing.get(field) == val:
                    raise DuplicateKeyError(f"Duplicate key on {self.name}.{field}: {val}")

    async def insert_one(self, doc: Dict[str, Any], session: Any = None) -> InMemoryResult:
        new_doc = copy.deepcopy(doc)
        if "_id" not in new_doc or new_doc["_id"] is None:
            new_doc["_id"] = ObjectId()
        self._check_unique(new_doc)
        self.docs.append(new_doc)
        return InMemoryResult(inserted_id=new_doc["_id"])

    async def insert_many(self, docs: List[Dict[str, Any]], session: Any = None) -> InMemoryResult:
        ids = []
        for d in docs:
            res = await self.insert_one(d, session=session)
            ids.append(res.inserted_id)
        return InMemoryResult(inserted_ids=ids)

    async def find_one(
        self, filter_query: Dict[str, Any], projection: Any = None, sort: Any = None, session: Any = None
    ) -> Optional[Dict[str, Any]]:
        matches = [d for d in self.docs if _match_doc(d, filter_query)]
        if sort:
            cursor = InMemoryCursor(matches).sort(sort).limit(1)
            listed = await cursor.to_list(1)
            return listed[0] if listed else None
        return copy.deepcopy(matches[0]) if matches else None

    def find(self, filter_query: Dict[str, Any], projection: Any = None, session: Any = None) -> InMemoryCursor:
        matches = [d for d in self.docs if _match_doc(d, filter_query)]
        if projection and isinstance(projection, dict):
            include_keys = [k for k, v in projection.items() if v == 1]
            if include_keys:
                projected_matches = []
                for m in matches:
                    item = {k: m[k] for k in include_keys if k in m}
                    if projection.get("_id", 1) != 0 and "_id" in m:
                        item["_id"] = m["_id"]
                    projected_matches.append(item)
                matches = projected_matches
        return InMemoryCursor(matches)

    async def count_documents(self, filter_query: Dict[str, Any], session: Any = None) -> int:
        return sum(1 for d in self.docs if _match_doc(d, filter_query))

    def _apply_update(self, doc: Dict[str, Any], update: Dict[str, Any]) -> None:
        for op, fields in update.items():
            if op == "$set":
                for k, v in fields.items():
                    _set_nested(doc, k, copy.deepcopy(v))
            elif op == "$inc":
                for k, v in fields.items():
                    cur = _get_nested(doc, k) or 0
                    _set_nested(doc, k, cur + v)
            elif op == "$push":
                for k, v in fields.items():
                    cur = doc.setdefault(k, [])
                    cur.append(copy.deepcopy(v))
            elif op == "$pull":
                for k, cond in fields.items():
                    cur = doc.get(k, [])
                    if isinstance(cond, dict):
                        doc[k] = [item for item in cur if not (isinstance(item, dict) and _match_doc(item, cond))]
                    else:
                        doc[k] = [item for item in cur if item != cond]

    async def update_one(
        self, filter_query: Dict[str, Any], update: Dict[str, Any], upsert: bool = False, session: Any = None
    ) -> InMemoryResult:
        for d in self.docs:
            if _match_doc(d, filter_query):
                self._apply_update(d, update)
                return InMemoryResult(modified_count=1)
        if upsert:
            base = {k: copy.deepcopy(v) for k, v in filter_query.items() if not k.startswith("$") and not isinstance(v, dict)}
            self._apply_update(base, update)
            await self.insert_one(base)
            return InMemoryResult(modified_count=1)
        return InMemoryResult(modified_count=0)

    async def update_many(
        self, filter_query: Dict[str, Any], update: Dict[str, Any], session: Any = None
    ) -> InMemoryResult:
        count = 0
        for d in self.docs:
            if _match_doc(d, filter_query):
                self._apply_update(d, update)
                count += 1
        return InMemoryResult(modified_count=count)

    async def find_one_and_update(
        self,
        filter_query: Dict[str, Any],
        update: Dict[str, Any],
        upsert: bool = False,
        return_document: Any = ReturnDocument.BEFORE,
        session: Any = None,
    ) -> Optional[Dict[str, Any]]:
        for d in self.docs:
            if _match_doc(d, filter_query):
                before = copy.deepcopy(d)
                self._apply_update(d, update)
                return copy.deepcopy(d) if return_document == ReturnDocument.AFTER else before
        if upsert:
            base = {k: copy.deepcopy(v) for k, v in filter_query.items() if not k.startswith("$") and not isinstance(v, dict)}
            self._apply_update(base, update)
            res = await self.insert_one(base)
            inserted = await self.find_one({"_id": res.inserted_id})
            return inserted
        return None

    async def delete_one(self, filter_query: Dict[str, Any], session: Any = None) -> InMemoryResult:
        for idx, d in enumerate(self.docs):
            if _match_doc(d, filter_query):
                self.docs.pop(idx)
                return InMemoryResult(deleted_count=1)
        return InMemoryResult(deleted_count=0)

    async def delete_many(self, filter_query: Dict[str, Any], session: Any = None) -> InMemoryResult:
        before = len(self.docs)
        self.docs = [d for d in self.docs if not _match_doc(d, filter_query)]
        return InMemoryResult(deleted_count=before - len(self.docs))

    async def aggregate(self, pipeline: List[Dict[str, Any]]) -> InMemoryCursor:
        rows: List[Dict[str, Any]] = [copy.deepcopy(d) for d in self.docs]
        for stage in pipeline:
            if "$geoNear" in stage:
                gn = stage["$geoNear"]
                lon, lat = gn["near"]["coordinates"]
                max_d = gn.get("maxDistance", float("inf"))
                q = gn.get("query", {})
                out = []
                for r in rows:
                    if q and not _match_doc(r, q):
                        continue
                    loc = r.get("current_location") or {}
                    coords = loc.get("coordinates")
                    if not coords:
                        continue
                    dist = _haversine_meters(lon, lat, coords[0], coords[1])
                    if dist <= max_d:
                        r[gn["distanceField"]] = dist
                        out.append(r)
                out.sort(key=lambda x: x[gn["distanceField"]])
                rows = out
            elif "$match" in stage:
                rows = [r for r in rows if _match_doc(r, stage["$match"])]
            elif "$unwind" in stage:
                uw = stage["$unwind"]
                path = uw["path"].lstrip("$") if isinstance(uw, dict) else uw.lstrip("$")
                preserve = uw.get("preserveNullAndEmptyArrays", False) if isinstance(uw, dict) else False
                out = []
                for r in rows:
                    arr = _get_nested(r, path)
                    if isinstance(arr, list) and arr:
                        for elem in arr:
                            clone = copy.deepcopy(r)
                            clone[path] = elem
                            out.append(clone)
                    elif preserve:
                        clone = copy.deepcopy(r)
                        clone[path] = None
                        out.append(clone)
                rows = out
            elif "$lookup" in stage:
                lk = stage["$lookup"]
                foreign_docs = self.db[lk["from"]].docs
                for r in rows:
                    lval = _get_nested(r, lk["localField"])
                    r[lk["as"]] = [copy.deepcopy(fd) for fd in foreign_docs if fd.get(lk["foreignField"]) == lval]
            elif "$group" in stage:
                grp = stage["$group"]
                buckets: Dict[Any, List[Dict[str, Any]]] = {}
                for r in rows:
                    gid_spec = grp["_id"]
                    if gid_spec is None:
                        gid = None
                    elif isinstance(gid_spec, dict) and "$dateToString" in gid_spec:
                        df = gid_spec["$dateToString"]["date"].lstrip("$")
                        dt = _get_nested(r, df)
                        gid = dt.strftime("%Y-%m-%d") if isinstance(dt, datetime) else str(dt)[:10]
                    elif isinstance(gid_spec, dict) and "$ifNull" in gid_spec:
                        expr, fallback = gid_spec["$ifNull"]
                        v = _get_nested(r, expr.lstrip("$"))
                        gid = v if v is not None else fallback
                    else:
                        gid = _get_nested(r, gid_spec.lstrip("$")) if isinstance(gid_spec, str) else gid_spec
                    buckets.setdefault(gid, []).append(r)

                grouped = []
                for gid, items in buckets.items():
                    out_row: Dict[str, Any] = {"_id": gid}
                    for field, acc in grp.items():
                        if field == "_id":
                            continue
                        if "$sum" in acc:
                            target = acc["$sum"]
                            out_row[field] = len(items) if target == 1 else sum(_get_nested(x, target.lstrip("$")) or 0 for x in items)
                        elif "$avg" in acc:
                            target = acc["$avg"].lstrip("$")
                            vals = [_get_nested(x, target) or 0 for x in items]
                            out_row[field] = sum(vals) / len(vals) if vals else 0
                        elif "$first" in acc:
                            out_row[field] = _get_nested(items[0], acc["$first"].lstrip("$"))
                    grouped.append(out_row)
                rows = grouped
            elif "$sort" in stage:
                for field, direction in reversed(list(stage["$sort"].items())):
                    rows.sort(key=lambda d: d.get(field) or 0, reverse=(direction < 0))
            elif "$limit" in stage:
                rows = rows[: stage["$limit"]]
            elif "$project" in stage:
                proj = stage["$project"]
                projected = []
                for r in rows:
                    item: Dict[str, Any] = {}
                    include_id = proj.get("_id", 1) != 0
                    if include_id and "_id" in r:
                        item["_id"] = r["_id"]
                    for k, v in proj.items():
                        if k == "_id" and v == 0:
                            continue
                        if v == 1:
                            item[k] = r.get(k)
                        elif isinstance(v, str) and v.startswith("$"):
                            item[k] = r.get(v.lstrip("$"))
                        elif isinstance(v, dict) and "$toString" in v:
                            item[k] = str(r.get(v["$toString"].lstrip("$")))
                        elif isinstance(v, dict) and "$round" in v:
                            src, dec = v["$round"]
                            item[k] = round(float(r.get(src.lstrip("$"), 0)), dec)
                    projected.append(item)
                rows = projected
        return InMemoryCursor(rows)


class InMemoryDatabase:
    def __init__(self, name: str = "stylehub_db") -> None:
        self.name = name
        self._collections: Dict[str, InMemoryCollection] = {}

    def __getitem__(self, name: str) -> InMemoryCollection:
        if name not in self._collections:
            self._collections[name] = InMemoryCollection(self, name)
        return self._collections[name]

    async def list_collection_names(self) -> List[str]:
        return list(self._collections.keys())

    async def create_collection(self, name: str, **kwargs: Any) -> InMemoryCollection:
        return self[name]

    async def command(self, cmd: Any) -> Dict[str, Any]:
        return {"ok": 1}


@pytest_asyncio.fixture
async def test_db(monkeypatch):
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("SMTP_PASSWORD", "")
    get_settings.cache_clear()
    db = InMemoryDatabase("stylehub_db")
    db_manager.set_database_override(db, supports_transactions=False)
    for name in COLLECTION_NAMES:
        await db.create_collection(name)
        if name in COLLECTION_INDEXES:
            await db[name].create_indexes(COLLECTION_INDEXES[name])
    return db


@pytest_asyncio.fixture
async def client(test_db):
    from app.utils.seed import seed_database

    await seed_database(test_db)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
