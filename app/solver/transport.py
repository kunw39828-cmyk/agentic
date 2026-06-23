"""Transport recommendation and post-processing for route plans."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.models.schemas import DayPlanResult, POI, ScheduleStop
from app.tools.amap_routes import get_best_route

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

MODE_ICON = {
    "步行": "🚶",
    "骑行": "🚲",
    "地铁": "🚇",
    "公交": "🚌",
    "地铁+步行": "🚇",
}


@dataclass
class TransportLeg:
    mode: str
    minutes: int
    distance_km: float
    cost: int
    detail: str
    tip: str = ""


def _time_to_minutes(value: str) -> int:
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def _minutes_to_time(value: int) -> str:
    value = max(0, min(value, 24 * 60 - 1))
    return f"{value // 60:02d}:{value % 60:02d}"


@lru_cache
def _load_metro() -> list[dict]:
    path = DATA_DIR / "wuhan_metro.json"
    return json.loads(path.read_text(encoding="utf-8"))


def haversine_km(a: POI, b: POI) -> float:
    radius = 6371.0
    lat1, lon1 = math.radians(a.lat), math.radians(a.lng)
    lat2, lon2 = math.radians(b.lat), math.radians(b.lng)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(value))


def _nearest_metro(poi: POI, max_km: float = 1.2) -> dict | None:
    best, best_km = None, max_km
    for station in _load_metro():
        dlat = math.radians(station["lat"] - poi.lat)
        dlng = math.radians(station["lng"] - poi.lng)
        km = math.sqrt(dlat**2 + dlng**2) * 6371
        if km < best_km:
            best_km = km
            best = station
    return best


def recommend_leg(from_poi: POI, to_poi: POI) -> TransportLeg:
    """Recommend a practical low-cost transport leg."""

    amap_route = get_best_route(
        origin_lng=from_poi.lng,
        origin_lat=from_poi.lat,
        dest_lng=to_poi.lng,
        dest_lat=to_poi.lat,
        city=to_poi.city,
        prefer_mode="commute",
    )
    if amap_route:
        return TransportLeg(
            mode=amap_route.mode,
            minutes=amap_route.duration_minutes,
            distance_km=amap_route.distance_km,
            cost=amap_route.cost,
            detail=amap_route.detail,
            tip="高德路线规划结果",
        )

    km = haversine_km(from_poi, to_poi)
    metro_from = _nearest_metro(from_poi)
    metro_to = _nearest_metro(to_poi)

    if km < 0.9:
        minutes = max(10, int(km / 4.5 * 60))
        return TransportLeg(
            mode="步行",
            minutes=minutes,
            distance_km=round(km, 1),
            cost=0,
            detail=f"步行 {km:.1f}km，约{minutes}分钟",
            tip="这一段直接走过去最稳。",
        )

    if km < 2.5:
        minutes = max(12, int(km / 12 * 60) + 5)
        return TransportLeg(
            mode="骑行",
            minutes=minutes,
            distance_km=round(km, 1),
            cost=2,
            detail=f"共享单车 {km:.1f}km，约{minutes}分钟，¥2",
            tip="近距离用共享单车通常最省时间。",
        )

    if metro_from and metro_to and metro_from["name"] != metro_to["name"]:
        minutes = max(18, int(km / 24 * 60) + 12)
        cost = 3 if km < 8 else 4
        return TransportLeg(
            mode="地铁",
            minutes=minutes,
            distance_km=round(km, 1),
            cost=cost,
            detail=(
                f"地铁{metro_from['line']} {metro_from['name']}站"
                f" -> {metro_to['name']}站，约{minutes}分钟，¥{cost}"
            ),
            tip="这段坐地铁更稳，不容易堵。",
        )

    if km < 7:
        minutes = max(20, int(km / 16 * 60) + 10)
        return TransportLeg(
            mode="公交",
            minutes=minutes,
            distance_km=round(km, 1),
            cost=2,
            detail=f"公交约{minutes}分钟（{km:.1f}km），¥2",
            tip="高峰期建议多留一点机动时间。",
        )

    if metro_from:
        minutes = max(28, int(km / 22 * 60) + 15)
        return TransportLeg(
            mode="地铁+步行",
            minutes=minutes,
            distance_km=round(km, 1),
            cost=4,
            detail=f"地铁接驳+步行，约{minutes}分钟，¥4",
            tip="远距离用地铁更稳，最后一小段步行补齐。",
        )

    minutes = max(28, int(km / 16 * 60) + 12)
    return TransportLeg(
        mode="公交",
        minutes=minutes,
        distance_km=round(km, 1),
        cost=2,
        detail=f"公交约{minutes}分钟（{km:.1f}km），¥2",
        tip="这段先按公交估算，真实出发前最好再看一次地图。",
    )


def enrich_stops_transport(stops: list[ScheduleStop], start_time: str = "09:00") -> list[ScheduleStop]:
    """Fill transport details and recompute the actual time axis."""

    if not stops:
        return stops

    enriched: list[ScheduleStop] = []
    current_time = _time_to_minutes(start_time)

    for index, stop in enumerate(stops):
        if index == 0:
            arrive = max(current_time + 20, _time_to_minutes(stop.poi.open_time))
            leave = arrive + stop.poi.duration_minutes
            leave = min(leave, _time_to_minutes(stop.poi.close_time))
            enriched.append(
                stop.model_copy(
                    update={
                        "arrive_time": _minutes_to_time(arrive),
                        "leave_time": _minutes_to_time(leave),
                        "travel_minutes_from_prev": 20,
                        "transport_mode": "出发",
                        "transport_detail": "从市区常见出发点估算，预留约20分钟到第一站",
                        "transport_cost": 0,
                        "distance_km": 0,
                    }
                )
            )
            current_time = leave
            continue

        previous_stop = enriched[index - 1]
        leg = recommend_leg(previous_stop.poi, stop.poi)
        arrive = max(current_time + leg.minutes, _time_to_minutes(stop.poi.open_time))
        leave = min(arrive + stop.poi.duration_minutes, _time_to_minutes(stop.poi.close_time))

        enriched.append(
            stop.model_copy(
                update={
                    "arrive_time": _minutes_to_time(arrive),
                    "leave_time": _minutes_to_time(leave),
                    "travel_minutes_from_prev": leg.minutes,
                    "transport_mode": leg.mode,
                    "transport_detail": leg.detail,
                    "transport_cost": leg.cost,
                    "distance_km": leg.distance_km,
                }
            )
        )
        current_time = leave

    return enriched


def build_route_guide(stops: list[ScheduleStop]) -> str:
    """Generate a readable route guide with transport details."""

    if not stops:
        return "暂无路线"

    lines = ["【推荐路线】"]
    for index, stop in enumerate(stops, 1):
        lines.append(f"{index}. {stop.arrive_time}-{stop.leave_time}  {stop.poi.name}（门票¥{stop.cost}）")
        if index > 1 and stop.transport_detail:
            icon = MODE_ICON.get(stop.transport_mode, "->")
            lines.append(f"   {icon} {stop.transport_detail}")

    transport_total = sum(stop.transport_cost for stop in stops)
    ticket_total = sum(stop.cost for stop in stops)
    travel_total = sum(stop.travel_minutes_from_prev for stop in stops)
    lines.append("")
    lines.append(f"门票合计 ¥{ticket_total}  |  交通合计 ¥{transport_total}  |  路上约 {travel_total} 分钟")
    return "\n".join(lines)


def apply_transport_to_plan(plan: DayPlanResult, start_time: str = "09:00") -> DayPlanResult:
    """Apply transport recommendations and synchronize summary metrics."""

    stops = enrich_stops_transport(plan.stops, start_time=start_time)
    transport_total = sum(stop.transport_cost for stop in stops)
    route_guide = build_route_guide(stops)

    route_names = " -> ".join(stop.poi.name for stop in stops) or "（无安排）"
    total_cost = plan.total_ticket_cost + plan.estimated_food_cost + transport_total
    summary = (
        f"{plan.city}一日游：{len(stops)}站，门票¥{plan.total_ticket_cost}，"
        f"交通¥{transport_total}，餐饮预估¥{plan.estimated_food_cost}，"
        f"总花费约¥{total_cost}。路线：{route_names}"
    )

    return plan.model_copy(
        update={
            "stops": stops,
            "total_travel_minutes": sum(stop.travel_minutes_from_prev for stop in stops),
            "transport_cost_total": transport_total,
            "total_cost": total_cost,
            "route_guide": route_guide,
            "summary": summary,
        }
    )
