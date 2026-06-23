"""Amap route planning helpers with cache-aware parsing and realistic mode selection."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.config import settings

CACHE_DIR = settings.project_root / "output" / "cache" / "amap"
AMAP_BASE_URL = "https://restapi.amap.com/v5/direction"
TRANSIT_CITY_CODES = {
    "北京": "110000",
    "北京市": "110000",
    "上海": "310000",
    "上海市": "310000",
    "广州": "440100",
    "广州市": "440100",
    "深圳": "440300",
    "深圳市": "440300",
    "杭州": "330100",
    "杭州市": "330100",
    "南京": "320100",
    "南京市": "320100",
    "成都": "510100",
    "成都市": "510100",
    "重庆": "500000",
    "重庆市": "500000",
    "西安": "610100",
    "西安市": "610100",
    "武汉": "420100",
    "武汉市": "420100",
}


@dataclass
class AmapRouteResult:
    mode: str
    duration_minutes: int
    distance_km: float
    cost: int
    detail: str
    raw: dict[str, Any] | None = None


def get_best_route(
    origin_lng: float,
    origin_lat: float,
    dest_lng: float,
    dest_lat: float,
    city: str = "",
    prefer_mode: str = "balanced",
) -> AmapRouteResult | None:
    """Try multiple Amap modes and return the most practical route."""

    if not settings.amap_api_key:
        return None

    candidates: list[AmapRouteResult] = []
    for mode in ("walking", "bicycling", "transit", "driving"):
        route = _fetch_route(
            mode=mode,
            origin_lng=origin_lng,
            origin_lat=origin_lat,
            dest_lng=dest_lng,
            dest_lat=dest_lat,
            city=city,
        )
        if route:
            candidates.append(route)

    if not candidates:
        return None
    return _pick_best(candidates, prefer_mode)


def _fetch_route(
    mode: str,
    origin_lng: float,
    origin_lat: float,
    dest_lng: float,
    dest_lat: float,
    city: str,
) -> AmapRouteResult | None:
    cache_key = _cache_key(mode, origin_lng, origin_lat, dest_lng, dest_lat, city)
    cached = _read_cache(cache_key)
    if cached:
        parsed = _parse_route(mode, cached)
        if parsed:
            return parsed

    params = _build_params(mode, origin_lng, origin_lat, dest_lng, dest_lat, city)
    url = _build_url(mode)
    try:
        with httpx.Client(timeout=8.0) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
    except Exception:
        return None

    if str(payload.get("status")) != "1":
        return None

    parsed = _parse_route(mode, payload)
    if not parsed:
        return None

    _write_cache(cache_key, payload)
    return parsed


def _build_params(
    mode: str,
    origin_lng: float,
    origin_lat: float,
    dest_lng: float,
    dest_lat: float,
    city: str,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "key": settings.amap_api_key,
        "origin": f"{origin_lng:.6f},{origin_lat:.6f}",
        "destination": f"{dest_lng:.6f},{dest_lat:.6f}",
    }

    if mode == "driving":
        params["show_fields"] = "cost"
    elif mode == "transit":
        city_code = _resolve_transit_city_code(city)
        if city_code:
            params["city1"] = city_code
            params["city2"] = city_code
        elif city:
            params["city1"] = city
            params["city2"] = city
        params["show_fields"] = "cost,navi"
    return params


def _build_url(mode: str) -> str:
    if mode == "transit":
        return f"{AMAP_BASE_URL}/transit/integrated"
    return f"{AMAP_BASE_URL}/{mode}"


def _resolve_transit_city_code(city: str) -> str:
    city = city.strip()
    return TRANSIT_CITY_CODES.get(city, "")


def _parse_route(mode: str, payload: dict[str, Any]) -> AmapRouteResult | None:
    try:
        if mode == "walking":
            route = payload.get("route") or {}
            path = (route.get("paths") or [None])[0]
            if not path:
                return None
            distance_m = _safe_float(path.get("distance"))
            duration_s = _extract_duration_seconds(path)
            if duration_s <= 0:
                return None
            minutes = _seconds_to_minutes(duration_s)
            distance_km = round(distance_m / 1000, 1)
            return AmapRouteResult(
                mode="步行",
                duration_minutes=minutes,
                distance_km=distance_km,
                cost=0,
                detail=f"高德步行约{minutes}分钟（{distance_km:.1f}km）",
                raw=payload,
            )

        if mode == "bicycling":
            route = payload.get("data") or payload.get("route") or {}
            path = (route.get("paths") or [None])[0]
            if not path:
                return None
            distance_m = _safe_float(path.get("distance"))
            duration_s = _extract_duration_seconds(path)
            if duration_s <= 0:
                return None
            minutes = _seconds_to_minutes(duration_s)
            distance_km = round(distance_m / 1000, 1)
            return AmapRouteResult(
                mode="骑行",
                duration_minutes=minutes,
                distance_km=distance_km,
                cost=2,
                detail=f"高德骑行约{minutes}分钟（{distance_km:.1f}km）",
                raw=payload,
            )

        if mode == "driving":
            route = payload.get("route") or {}
            path = (route.get("paths") or [None])[0]
            if not path:
                return None
            distance_m = _safe_float(path.get("distance"))
            duration_s = _extract_duration_seconds(path)
            if duration_s <= 0:
                return None
            minutes = _seconds_to_minutes(duration_s)
            distance_km = round(distance_m / 1000, 1)
            taxi_cost = _safe_int(route.get("taxi_cost"))
            if taxi_cost <= 0:
                taxi_cost = max(8, int(round(distance_km * 2.2)))
            return AmapRouteResult(
                mode="驾车",
                duration_minutes=minutes,
                distance_km=distance_km,
                cost=taxi_cost,
                detail=f"高德驾车约{minutes}分钟（{distance_km:.1f}km）",
                raw=payload,
            )

        if mode == "transit":
            route = payload.get("route") or {}
            transit = (route.get("transits") or [None])[0]
            if not transit:
                return None
            distance_m = _safe_float(transit.get("distance"))
            duration_s = _extract_duration_seconds(transit)
            if duration_s <= 0:
                return None
            price = _extract_price(transit)
            segments = transit.get("segments") or []
            mode_name = "公交/地铁" if _has_rail_transit(segments) else "公交"
            minutes = _seconds_to_minutes(duration_s)
            distance_km = round(distance_m / 1000, 1)
            return AmapRouteResult(
                mode=mode_name,
                duration_minutes=minutes,
                distance_km=distance_km,
                cost=price,
                detail=f"高德{mode_name}约{minutes}分钟（{distance_km:.1f}km），约{price}元",
                raw=payload,
            )
    except Exception:
        return None

    return None


def _extract_duration_seconds(payload: dict[str, Any]) -> float:
    for value in (
        payload.get("duration"),
        (payload.get("cost") or {}).get("duration"),
        (payload.get("time_info") or {}).get("duration"),
    ):
        seconds = _safe_float(value)
        if seconds > 0:
            return seconds
    return 0.0


def _extract_price(transit: dict[str, Any]) -> int:
    for value in (
        (transit.get("cost") or {}).get("transit_fee"),
        (transit.get("cost") or {}).get("price"),
        transit.get("price"),
    ):
        price = _safe_float(value)
        if price > 0:
            return int(round(price))
    return 0


def _has_rail_transit(segments: list[dict[str, Any]]) -> bool:
    for segment in segments:
        bus_section = segment.get("bus") or {}
        for line in bus_section.get("buslines") or []:
            name = str(line.get("name", ""))
            if "地铁" in name or "号线" in name:
                return True
    return False


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _safe_int(value: Any) -> int:
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return 0


def _seconds_to_minutes(seconds: float) -> int:
    return max(1, int(round(seconds / 60)))


def _pick_best(candidates: list[AmapRouteResult], prefer_mode: str) -> AmapRouteResult:
    walking = sorted(
        [item for item in candidates if item.mode == "步行"],
        key=lambda item: (item.duration_minutes, item.distance_km),
    )
    bicycling = sorted(
        [item for item in candidates if item.mode == "骑行"],
        key=lambda item: (item.duration_minutes, item.distance_km),
    )
    transit = sorted(
        [item for item in candidates if item.mode.startswith("公交")],
        key=lambda item: (item.duration_minutes, item.cost),
    )
    driving = sorted(
        [item for item in candidates if item.mode == "驾车"],
        key=lambda item: (item.duration_minutes, item.cost),
    )

    short_walk = [item for item in walking if item.distance_km <= 1.5 and item.duration_minutes <= 25]
    short_ride = [item for item in bicycling if item.distance_km <= 5.0 and item.duration_minutes <= 35]
    medium_ride = [item for item in bicycling if item.distance_km <= 8.0 and item.duration_minutes <= 45]

    if prefer_mode == "public_transit":
        if transit:
            return transit[0]
        if short_walk:
            return short_walk[0]
        if short_ride:
            return short_ride[0]
        if driving:
            return driving[0]
        if walking:
            return walking[0]
        return sorted(candidates, key=lambda item: (item.duration_minutes, item.cost))[0]

    if prefer_mode in {"commute", "balanced"}:
        if short_walk:
            return short_walk[0]
        if transit:
            return transit[0]
        if short_ride:
            return short_ride[0]
        if driving:
            return driving[0]
        if walking:
            return walking[0]
        return sorted(candidates, key=lambda item: (item.duration_minutes, item.cost))[0]

    if prefer_mode in {"cheap", "budget"}:
        if short_walk:
            return short_walk[0]
        if transit:
            return sorted(transit, key=lambda item: (item.cost, item.duration_minutes))[0]
        if short_ride:
            return sorted(short_ride, key=lambda item: (item.cost, item.duration_minutes))[0]
        if driving:
            return driving[0]
        if medium_ride:
            return sorted(medium_ride, key=lambda item: (item.cost, item.duration_minutes))[0]
        if walking:
            return walking[0]
        return sorted(candidates, key=lambda item: (item.duration_minutes, item.cost))[0]

    if prefer_mode in {"fast", "time"}:
        pool = [item for item in candidates if item.mode != "步行" or item.distance_km <= 2.0]
        return sorted(pool or candidates, key=lambda item: (item.duration_minutes, item.cost))[0]

    return sorted(candidates, key=lambda item: (item.duration_minutes, item.cost))[0]


def _cache_key(
    mode: str,
    origin_lng: float,
    origin_lat: float,
    dest_lng: float,
    dest_lat: float,
    city: str,
) -> str:
    return "_".join(
        [
            mode,
            city or "default",
            f"{origin_lng:.4f}",
            f"{origin_lat:.4f}",
            f"{dest_lng:.4f}",
            f"{dest_lat:.4f}",
        ]
    ).replace(".", "d")


def _read_cache(cache_key: str) -> dict[str, Any] | None:
    path = CACHE_DIR / f"{cache_key}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_cache(cache_key: str, payload: dict[str, Any]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    (CACHE_DIR / f"{cache_key}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
