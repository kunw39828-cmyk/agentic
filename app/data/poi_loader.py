from __future__ import annotations

import json
from functools import lru_cache

from app.data.db import get_connection, init_database
from app.models.schemas import POI

SUPPORTED_CITY_ALIASES = {
    "武汉": "武汉",
    "江城": "武汉",
    "北京": "北京",
    "帝都": "北京",
    "上海": "上海",
    "魔都": "上海",
    "广州": "广州",
    "羊城": "广州",
    "深圳": "深圳",
    "杭州": "杭州",
    "南京": "南京",
    "金陵": "南京",
    "成都": "成都",
    "蓉城": "成都",
    "重庆": "重庆",
    "山城": "重庆",
    "西安": "西安",
    "长安": "西安",
}


class UnsupportedCityError(ValueError):
    """Raised when the requested city is not covered by the local dataset."""


def normalize_city_name(city: str | None) -> str:
    normalized = (city or "").strip().replace("市", "")
    if not normalized:
        return "武汉"
    return SUPPORTED_CITY_ALIASES.get(normalized, normalized)


def ensure_supported_city(city: str | None) -> str:
    normalized = normalize_city_name(city)
    city_names = set(list_supported_cities())
    if normalized not in city_names:
        raise UnsupportedCityError(
            f"目前本地数据还没覆盖 {normalized}。我已经把架构改成多城市版了，接下来可以继续往库里补这个城市。"
        )
    return normalized


def _row_to_poi(row, tags: list[str]) -> POI:
    return POI(
        id=row["id"],
        name=row["name"],
        city=row["city_name"],
        lat=row["lat"],
        lng=row["lng"],
        category=row["category"],
        tags=tags,
        ticket_price=row["ticket_price"],
        student_ticket=row["student_ticket"],
        duration_minutes=row["duration_minutes"],
        open_time=row["open_time"],
        close_time=row["close_time"],
        closed_days=json.loads(row["closed_days"]),
        photo_score=row["photo_score"],
        stamina_cost=row["stamina_cost"],
        description=row["description"],
    )


@lru_cache
def list_supported_cities() -> tuple[str, ...]:
    init_database()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT DISTINCT c.name
            FROM cities c
            JOIN pois p ON p.city_code = c.code
            ORDER BY c.name
            """
        ).fetchall()
    return tuple(row["name"] for row in rows)


@lru_cache
def load_pois_by_city_name(city: str) -> list[POI]:
    init_database()
    normalized = ensure_supported_city(city)
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT p.*, c.name AS city_name
            FROM pois p
            JOIN cities c ON c.code = p.city_code
            WHERE c.name = ?
            ORDER BY p.name
            """,
            (normalized,),
        ).fetchall()
        tags_rows = conn.execute(
            """
            SELECT poi_id, tag
            FROM poi_tags
            WHERE poi_id IN (
                SELECT p.id
                FROM pois p
                JOIN cities c ON c.code = p.city_code
                WHERE c.name = ?
            )
            """,
            (normalized,),
        ).fetchall()

    tags_map: dict[str, list[str]] = {}
    for tag_row in tags_rows:
        tags_map.setdefault(tag_row["poi_id"], []).append(tag_row["tag"])

    return [_row_to_poi(row, tags_map.get(row["id"], [])) for row in rows]


def load_wuhan_pois() -> list[POI]:
    return load_pois_by_city_name("武汉")


def get_pois_by_city(city: str) -> list[POI]:
    return load_pois_by_city_name(city)
