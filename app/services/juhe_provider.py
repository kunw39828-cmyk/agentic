"""Juhe.cn (聚合数据) travel API provider.

API docs: https://www.juhe.cn/docs

Free tier limits apply.  Set JUHE_API_KEY in .env to activate.

Supported endpoints (juhe.cn):
  - Flight search:    /flight/search
  - Train search:     /train/ticket
  - Hotel search:     /hotel/search  (may need separate partner)
  - Scenic tickets:   /scenic/ticket (may need separate partner)

Note: 聚合数据 API 可能需要企业认证才能开通部分接口。
如果无法开通，可以切换到 mock provider。
"""

from __future__ import annotations

import logging
import time
from urllib.parse import urlencode

import requests

from app.config import settings
from app.models.schemas import Flight, Hotel, ScenicTicket, Train
from app.services.base import AbstractTravelProvider

logger = logging.getLogger(__name__)

JUHE_BASE = "https://apis.juhe.cn"


class JuheTravelProvider(AbstractTravelProvider):
    """聚合数据 API provider for travel search.

    Requires settings.juhe_api_key to be configured.
    Falls back gracefully when APIs are unavailable.
    """

    name = "juhe"

    def __init__(self):
        self._api_key = settings.juhe_api_key or ""

    def _get(self, path: str, params: dict) -> dict | None:
        if not self._api_key:
            return None
        params["key"] = self._api_key
        params["timestamp"] = str(int(time.time()))
        url = f"{JUHE_BASE}{path}?{urlencode(params)}"
        try:
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            if data.get("error_code") == 0:
                return data.get("result", data)
            logger.warning("Juhe API returned error: %s", data.get("reason", data))
            return None
        except requests.exceptions.Timeout:
            logger.warning("Juhe API timeout: %s", path)
            return None
        except requests.exceptions.ConnectionError:
            logger.warning("Juhe API connection error: %s", path)
            return None
        except Exception:
            logger.exception("Juhe API unexpected error for %s", path)
            return None

    def search_flights(
        self,
        from_city: str,
        to_city: str,
        date: str,
        budget: int | None = None,
    ) -> list[Flight]:
        """Search flights via Juhe API (stub — needs verified endpoint)."""
        result = self._get("/flight/search", {
            "from": from_city,
            "to": to_city,
            "date": date,
        })
        if not result:
            return []

        flights: list[Flight] = []
        for item in result.get("list", [])[:15]:
            price = int(item.get("price", 0))
            if budget and price > budget:
                continue
            flights.append(Flight(
                airline=item.get("airline", ""),
                flight_no=item.get("flightNo", ""),
                departure_city=from_city,
                arrival_city=to_city,
                departure_time=item.get("depTime", ""),
                arrival_time=item.get("arrTime", ""),
                duration_minutes=int(item.get("duration", 0)),
                price=price,
                discount=float(item.get("discount", 1.0)),
                booking_url=item.get("bookUrl", ""),
                source="聚合数据",
            ))
        return sorted(flights, key=lambda f: f.price)

    def search_trains(
        self,
        from_city: str,
        to_city: str,
        date: str,
        budget: int | None = None,
        prefer_type: str = "不限",
    ) -> list[Train]:
        """Search trains via Juhe API (stub — needs verified endpoint)."""
        result = self._get("/train/ticket", {
            "from": from_city,
            "to": to_city,
            "date": date,
        })
        if not result:
            return []

        trains: list[Train] = []
        for item in result.get("list", [])[:15]:
            second_price = int(item.get("secondPrice", 0))
            if budget and second_price > budget:
                continue
            ttype = item.get("type", "")
            if prefer_type != "不限" and prefer_type not in ttype:
                continue
            trains.append(Train(
                train_no=item.get("trainNo", ""),
                train_type=ttype,
                departure_city=from_city,
                arrival_city=to_city,
                departure_time=item.get("depTime", ""),
                arrival_time=item.get("arrTime", ""),
                duration_minutes=int(item.get("duration", 0)),
                second_class_price=second_price,
                first_class_price=int(item.get("firstPrice", 0)),
                booking_url=item.get("bookUrl", ""),
                source="聚合数据",
            ))
        return sorted(trains, key=lambda t: t.second_class_price)

    def search_hotels(
        self,
        city: str,
        check_in: str,
        budget: int | None = None,
        min_rating: float = 3.0,
        prefer_type: str = "不限",
    ) -> list[Hotel]:
        """Search hotels via Juhe API (stub — needs verified endpoint)."""
        result = self._get("/hotel/search", {
            "city": city,
            "date": check_in,
        })
        if not result:
            return []

        hotels: list[Hotel] = []
        for item in result.get("list", [])[:15]:
            price = int(item.get("price", 0))
            if budget and price > budget:
                continue
            rating = float(item.get("rating", 4.0))
            if rating < min_rating:
                continue
            hotels.append(Hotel(
                hotel_id=str(item.get("id", "")),
                name=item.get("name", ""),
                city=city,
                district=item.get("district", ""),
                lat=float(item.get("lat", 0)),
                lng=float(item.get("lng", 0)),
                star_rating=int(item.get("star", 3)),
                price_per_night=price,
                review_score=rating,
                review_count=int(item.get("reviewCount", 0)),
                distance_to_center_km=float(item.get("distance", 0)),
                amenities=item.get("amenities", []),
                room_type=item.get("roomType", ""),
                booking_url=item.get("bookUrl", ""),
                source="聚合数据",
            ))
        return sorted(hotels, key=lambda h: h.price_per_night)

    def search_tickets(
        self,
        city: str,
        poi_names: list[str] | None = None,
        budget: int | None = None,
    ) -> list[ScenicTicket]:
        """Search scenic tickets via Juhe API (stub — needs verified endpoint)."""
        result = self._get("/scenic/ticket", {
            "city": city,
        })
        if not result:
            return []

        tickets: list[ScenicTicket] = []
        for item in result.get("list", [])[:15]:
            price = int(item.get("price", 0))
            if budget and price > budget:
                continue
            name = item.get("name", "")
            if poi_names and not any(n in name for n in poi_names):
                continue
            tickets.append(ScenicTicket(
                ticket_id=str(item.get("id", "")),
                poi_name=name,
                city=city,
                original_price=int(item.get("originalPrice", price)),
                discount_price=price,
                platform=item.get("platform", ""),
                booking_url=item.get("bookUrl", ""),
                source="聚合数据",
                tags=item.get("tags", []),
            ))
        return sorted(tickets, key=lambda t: t.discount_price)
