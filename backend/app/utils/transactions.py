"""Multi-document transaction runner with automatic standalone/mock fallback."""

import logging
from typing import Awaitable, Callable, Optional, Tuple, TypeVar

from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.errors import OperationFailure, PyMongoError

from app.config.database import DatabaseManager

logger = logging.getLogger("stylehub.transactions")
T = TypeVar("T")


async def run_in_transaction(
    db_mgr: DatabaseManager,
    work: Callable[[Optional[AsyncClientSession]], Awaitable[T]],
) -> Tuple[T, bool]:
    """
    Execute `work(session)` inside a MongoDB multi-document transaction when
    connected to a replica set or sharded cluster; otherwise execute cleanly
    without a session on standalone/test deployments.

    Returns (result, used_transaction).
    """
    if not db_mgr.supports_transactions or db_mgr._client is None:
        result = await work(None)
        return result, False

    try:
        async with db_mgr.client.start_session() as session:
            async with await session.start_transaction():
                result = await work(session)
                return result, True
    except OperationFailure as exc:
        # Code 20 / 263: IllegalOperation (Transactions not supported on standalone)
        if exc.code in (20, 263):
            logger.warning("Transactions unsupported on current topology; running sequentially.")
            result = await work(None)
            return result, False
        raise
    except PyMongoError:
        raise
