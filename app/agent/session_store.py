"""会话级路书缓存（内存 + 文件），供 replan / validate 使用。"""

from __future__ import annotations

import json
from contextvars import ContextVar
from pathlib import Path

from app.data.mongo_store import (
    append_roadbook_history,
    load_roadbook_payload,
    save_roadbook_payload,
)
from app.models.schemas import RoadbookResult

_current_session: ContextVar[str] = ContextVar("lvdaner_session_id", default="default")
_store: dict[str, RoadbookResult] = {}
SESSION_DIR = Path(__file__).resolve().parents[2] / "output" / "sessions"


def set_current_session(session_id: str) -> None:
    _current_session.set(session_id)


def get_current_session() -> str:
    return _current_session.get()


def _session_path(session_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in session_id)
    return SESSION_DIR / f"{safe}.json"


def save_roadbook(session_id: str, result: RoadbookResult, source: str = "plan") -> None:
    _store[session_id] = result
    payload = result.model_dump(mode="json")
    save_roadbook_payload(session_id, payload, source=source)
    append_roadbook_history(session_id, payload, source=source)
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    _session_path(session_id).write_text(
        result.model_dump_json(indent=2),
        encoding="utf-8",
    )


def get_roadbook(session_id: str | None = None) -> RoadbookResult | None:
    sid = session_id or get_current_session()
    if sid in _store:
        return _store[sid]
    mongo_payload = load_roadbook_payload(sid)
    if mongo_payload:
        result = RoadbookResult.model_validate(mongo_payload)
        _store[sid] = result
        return result
    path = _session_path(sid)
    if path.exists():
        result = RoadbookResult.model_validate_json(path.read_text(encoding="utf-8"))
        _store[sid] = result
        return result
    return None


def clear_roadbook(session_id: str | None = None) -> None:
    sid = session_id or get_current_session()
    _store.pop(sid, None)
    path = _session_path(sid)
    if path.exists():
        path.unlink()
