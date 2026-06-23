from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from app.config import settings

try:
    from pymongo import MongoClient
except Exception:  # pragma: no cover
    MongoClient = None

_INDEXES_READY = False


@lru_cache
def get_mongo_database():
    if not settings.mongodb_uri or MongoClient is None:
        return None
    client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=1500)
    return client[settings.mongodb_database]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_indexes(db) -> None:
    global _INDEXES_READY
    if _INDEXES_READY or db is None:
        return
    db.conversations.create_index("session_id", unique=True)
    db.roadbooks.create_index("session_id", unique=True)
    db.messages.create_index([("session_id", 1), ("created_at", -1)])
    db.messages.create_index([("interaction_id", 1), ("role", 1)])
    db.roadbook_history.create_index([("session_id", 1), ("version", -1)])
    db.roadbook_history.create_index([("session_id", 1), ("created_at", -1)])
    _INDEXES_READY = True


def is_mongo_enabled() -> bool:
    return get_mongo_database() is not None


def save_conversation_state(session_id: str, payload: dict[str, Any]) -> None:
    db = get_mongo_database()
    if db is None:
        return
    _ensure_indexes(db)
    db.conversations.update_one(
        {"session_id": session_id},
        {"$set": {"session_id": session_id, "state": payload, "updated_at": _utcnow()}},
        upsert=True,
    )


def load_conversation_state(session_id: str) -> dict[str, Any] | None:
    db = get_mongo_database()
    if db is None:
        return None
    _ensure_indexes(db)
    row = db.conversations.find_one({"session_id": session_id}, {"_id": 0, "state": 1})
    return row.get("state") if row else None


def save_roadbook_payload(session_id: str, payload: dict[str, Any], source: str = "plan") -> None:
    db = get_mongo_database()
    if db is None:
        return
    _ensure_indexes(db)
    db.roadbooks.update_one(
        {"session_id": session_id},
        {
            "$set": {
                "session_id": session_id,
                "roadbook": payload,
                "source": source,
                "updated_at": _utcnow(),
            }
        },
        upsert=True,
    )


def load_roadbook_payload(session_id: str) -> dict[str, Any] | None:
    db = get_mongo_database()
    if db is None:
        return None
    _ensure_indexes(db)
    row = db.roadbooks.find_one({"session_id": session_id}, {"_id": 0, "roadbook": 1})
    return row.get("roadbook") if row else None


def save_message(
    session_id: str,
    role: str,
    text: str,
    *,
    reply_kind: str | None = None,
    tools_used: list[str] | None = None,
    interaction_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    db = get_mongo_database()
    if db is None:
        return
    _ensure_indexes(db)
    db.messages.insert_one(
        {
            "session_id": session_id,
            "interaction_id": interaction_id,
            "role": role,
            "text": text,
            "reply_kind": reply_kind,
            "tools_used": tools_used or [],
            "metadata": metadata or {},
            "created_at": _utcnow(),
        }
    )


def list_messages(session_id: str, limit: int = 50) -> list[dict[str, Any]]:
    db = get_mongo_database()
    if db is None:
        return []
    _ensure_indexes(db)
    rows = db.messages.find({"session_id": session_id}, {"_id": 0}).sort("created_at", -1).limit(limit)
    return list(rows)


def append_roadbook_history(session_id: str, payload: dict[str, Any], source: str = "plan") -> None:
    db = get_mongo_database()
    if db is None:
        return
    _ensure_indexes(db)
    latest = db.roadbook_history.find_one(
        {"session_id": session_id},
        {"_id": 0, "version": 1},
        sort=[("version", -1)],
    )
    version = int(latest.get("version", 0)) + 1 if latest else 1
    preference = payload.get("preference") or {}
    plan = payload.get("plan") or {}
    db.roadbook_history.insert_one(
        {
            "session_id": session_id,
            "version": version,
            "source": source,
            "city": preference.get("city"),
            "query": preference.get("raw_query"),
            "summary": payload.get("lvdaner_comment"),
            "stop_count": len(plan.get("stops") or []),
            "total_cost": plan.get("total_cost"),
            "roadbook": payload,
            "created_at": _utcnow(),
        }
    )
