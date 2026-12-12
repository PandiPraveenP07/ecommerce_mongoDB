"""Indexed cursor-based (keyset) pagination helpers."""

import base64
import json
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from bson import ObjectId


def encode_cursor(sort_value: Any, oid: ObjectId) -> str:
    """Encode (sort_value, ObjectId) into an opaque URL-safe base64 cursor."""
    if isinstance(sort_value, datetime):
        val_type = "dt"
        val_raw: Any = sort_value.isoformat()
    elif isinstance(sort_value, (int, float)):
        val_type = "num"
        val_raw = sort_value
    else:
        val_type = "str"
        val_raw = str(sort_value)

    payload = {"t": val_type, "v": val_raw, "id": str(oid)}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: Optional[str]) -> Optional[Tuple[Any, ObjectId]]:
    """Decode cursor back into (sort_value, ObjectId) or raise ValueError."""
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        payload = json.loads(raw)
        oid = ObjectId(payload["id"])
        val_type = payload["t"]
        val_raw = payload["v"]
        if val_type == "dt":
            sort_val: Any = datetime.fromisoformat(val_raw)
        elif val_type == "num":
            sort_val = float(val_raw)
        else:
            sort_val = val_raw
        return sort_val, oid
    except Exception as exc:
        raise ValueError("Invalid pagination cursor") from exc


def build_keyset_filter(
    sort_field: str,
    sort_dir: int,
    cursor_tuple: Optional[Tuple[Any, ObjectId]],
) -> Dict[str, Any]:
    """Build an indexed MongoDB keyset filter for (sort_field, _id)."""
    if not cursor_tuple:
        return {}
    sort_val, last_id = cursor_tuple
    op = "$lt" if sort_dir < 0 else "$gt"
    return {
        "$or": [
            {sort_field: {op: sort_val}},
            {sort_field: sort_val, "_id": {op: last_id}},
        ]
    }
