"""Origin lookup helpers for station/start-point travel questions."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import POI


@dataclass(frozen=True)
class OriginPoint:
    name: str
    city: str
    lat: float
    lng: float


WUHAN_ORIGINS: tuple[OriginPoint, ...] = (
    OriginPoint(name="武汉东站", city="武汉", lat=30.5074, lng=114.4206),
    OriginPoint(name="武汉站", city="武汉", lat=30.6113, lng=114.4202),
    OriginPoint(name="汉口站", city="武汉", lat=30.6247, lng=114.2581),
    OriginPoint(name="武昌站", city="武汉", lat=30.5348, lng=114.3155),
    OriginPoint(name="天河机场", city="武汉", lat=30.7766, lng=114.2137),
)


def find_origin_point(text: str) -> OriginPoint | None:
    text = text.strip()
    for origin in WUHAN_ORIGINS:
        if origin.name in text:
            return origin
    return None


def origin_to_poi(origin: OriginPoint) -> POI:
    return POI(
        id=f"origin_{origin.name}",
        name=origin.name,
        city=origin.city,
        lat=origin.lat,
        lng=origin.lng,
        category="起点",
        tags=["起点"],
        ticket_price=0,
        student_ticket=0,
        duration_minutes=0,
        open_time="00:00",
        close_time="23:59",
        closed_days=[],
        photo_score=1,
        stamina_cost=1,
        description="用户当前出发点",
    )
