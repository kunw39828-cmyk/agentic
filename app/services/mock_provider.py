"""Mock travel provider with realistic demo data for development and testing."""

from __future__ import annotations

from app.models.schemas import Flight, Hotel, ScenicTicket, Train
from app.services.base import AbstractTravelProvider

# ---------------------------------------------------------------------------
# 国内主要城市之间的真实感模拟数据
# ---------------------------------------------------------------------------

_MOCK_FLIGHTS: dict[str, list[dict]] = {
    "北京-武汉": [
        {"airline": "中国国航", "flight_no": "CA8201", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "07:30", "arrival_time": "09:45", "duration_minutes": 135, "price": 380, "discount": 0.35, "source": "携程"},
        {"airline": "南方航空", "flight_no": "CZ3117", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "08:00", "arrival_time": "10:20", "duration_minutes": 140, "price": 280, "discount": 0.28, "source": "携程"},
        {"airline": "东方航空", "flight_no": "MU2453", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "10:30", "arrival_time": "12:50", "duration_minutes": 140, "price": 350, "discount": 0.32, "source": "去哪儿"},
        {"airline": "海南航空", "flight_no": "HU7605", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "14:00", "arrival_time": "16:15", "duration_minutes": 135, "price": 420, "discount": 0.40, "source": "同程"},
        {"airline": "南方航空", "flight_no": "CZ6602", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "19:30", "arrival_time": "21:50", "duration_minutes": 140, "price": 240, "discount": 0.22, "source": "携程"},
    ],
    "上海-武汉": [
        {"airline": "东方航空", "flight_no": "MU2501", "departure_city": "上海", "arrival_city": "武汉", "departure_time": "07:00", "arrival_time": "08:50", "duration_minutes": 110, "price": 320, "discount": 0.35, "source": "携程"},
        {"airline": "南方航空", "flight_no": "CZ3580", "departure_city": "上海", "arrival_city": "武汉", "departure_time": "09:30", "arrival_time": "11:20", "duration_minutes": 110, "price": 260, "discount": 0.28, "source": "去哪儿"},
        {"airline": "春秋航空", "flight_no": "9C8831", "departure_city": "上海", "arrival_city": "武汉", "departure_time": "13:00", "arrival_time": "14:50", "duration_minutes": 110, "price": 180, "discount": 0.20, "source": "春秋官网"},
        {"airline": "吉祥航空", "flight_no": "HO1125", "departure_city": "上海", "arrival_city": "武汉", "departure_time": "16:30", "arrival_time": "18:30", "duration_minutes": 120, "price": 290, "discount": 0.30, "source": "携程"},
    ],
    "广州-武汉": [
        {"airline": "南方航空", "flight_no": "CZ3705", "departure_city": "广州", "arrival_city": "武汉", "departure_time": "08:00", "arrival_time": "09:50", "duration_minutes": 110, "price": 350, "discount": 0.38, "source": "携程"},
        {"airline": "中国国航", "flight_no": "CA4301", "departure_city": "广州", "arrival_city": "武汉", "departure_time": "11:00", "arrival_time": "12:50", "duration_minutes": 110, "price": 310, "discount": 0.33, "source": "去哪儿"},
        {"airline": "深圳航空", "flight_no": "ZH9208", "departure_city": "广州", "arrival_city": "武汉", "departure_time": "15:30", "arrival_time": "17:20", "duration_minutes": 110, "price": 280, "discount": 0.30, "source": "同程"},
    ],
    "成都-武汉": [
        {"airline": "四川航空", "flight_no": "3U8701", "departure_city": "成都", "arrival_city": "武汉", "departure_time": "07:30", "arrival_time": "09:20", "duration_minutes": 110, "price": 400, "discount": 0.45, "source": "携程"},
        {"airline": "中国国航", "flight_no": "CA4508", "departure_city": "成都", "arrival_city": "武汉", "departure_time": "10:00", "arrival_time": "11:50", "duration_minutes": 110, "price": 360, "discount": 0.40, "source": "去哪儿"},
        {"airline": "成都航空", "flight_no": "EU2235", "departure_city": "成都", "arrival_city": "武汉", "departure_time": "13:30", "arrival_time": "15:20", "duration_minutes": 110, "price": 300, "discount": 0.35, "source": "同程"},
    ],
    "深圳-武汉": [
        {"airline": "南方航空", "flight_no": "CZ3901", "departure_city": "深圳", "arrival_city": "武汉", "departure_time": "08:30", "arrival_time": "10:20", "duration_minutes": 110, "price": 330, "discount": 0.38, "source": "携程"},
        {"airline": "深圳航空", "flight_no": "ZH9101", "departure_city": "深圳", "arrival_city": "武汉", "departure_time": "11:00", "arrival_time": "12:50", "duration_minutes": 110, "price": 290, "discount": 0.32, "source": "去哪儿"},
    ],
}

_MOCK_TRAINS: dict[str, list[dict]] = {
    "北京-武汉": [
        {"train_no": "G501", "train_type": "高铁", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "06:50", "arrival_time": "11:15", "duration_minutes": 265, "second_class_price": 520, "first_class_price": 832, "source": "12306"},
        {"train_no": "G517", "train_type": "高铁", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "09:00", "arrival_time": "13:28", "duration_minutes": 268, "second_class_price": 205, "first_class_price": 328, "source": "12306"},
        {"train_no": "D903", "train_type": "动车", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "19:30", "arrival_time": "06:20", "duration_minutes": 650, "second_class_price": 158, "first_class_price": 253, "source": "12306"},
        {"train_no": "K157", "train_type": "普快", "departure_city": "北京", "arrival_city": "武汉", "departure_time": "16:20", "arrival_time": "08:45", "duration_minutes": 985, "second_class_price": 112, "first_class_price": 0, "source": "12306"},
    ],
    "上海-武汉": [
        {"train_no": "G1720", "train_type": "高铁", "departure_city": "上海", "arrival_city": "武汉", "departure_time": "07:15", "arrival_time": "10:38", "duration_minutes": 203, "second_class_price": 336, "first_class_price": 538, "source": "12306"},
        {"train_no": "G598", "train_type": "高铁", "departure_city": "上海", "arrival_city": "武汉", "departure_time": "10:00", "arrival_time": "13:25", "duration_minutes": 205, "second_class_price": 298, "first_class_price": 477, "source": "12306"},
        {"train_no": "D3042", "train_type": "动车", "departure_city": "上海", "arrival_city": "武汉", "departure_time": "14:20", "arrival_time": "19:50", "duration_minutes": 330, "second_class_price": 189, "first_class_price": 302, "source": "12306"},
    ],
    "广州-武汉": [
        {"train_no": "G1102", "train_type": "高铁", "departure_city": "广州", "arrival_city": "武汉", "departure_time": "08:00", "arrival_time": "12:15", "duration_minutes": 255, "second_class_price": 465, "first_class_price": 744, "source": "12306"},
        {"train_no": "G832", "train_type": "高铁", "departure_city": "广州", "arrival_city": "武汉", "departure_time": "11:30", "arrival_time": "15:45", "duration_minutes": 255, "second_class_price": 385, "first_class_price": 616, "source": "12306"},
    ],
    "成都-武汉": [
        {"train_no": "D368", "train_type": "动车", "departure_city": "成都", "arrival_city": "武汉", "departure_time": "08:20", "arrival_time": "17:10", "duration_minutes": 530, "second_class_price": 326, "first_class_price": 522, "source": "12306"},
        {"train_no": "G3465", "train_type": "高铁", "departure_city": "成都", "arrival_city": "武汉", "departure_time": "09:00", "arrival_time": "15:28", "duration_minutes": 388, "second_class_price": 456, "first_class_price": 730, "source": "12306"},
    ],
}

_MOCK_HOTELS: dict[str, list[dict]] = {
    "武汉": [
        {"hotel_id": "wh_h001", "name": "武汉江汉路青年旅舍", "city": "武汉", "district": "江汉路", "lat": 30.579, "lng": 114.289, "star_rating": 2, "price_per_night": 55, "review_score": 4.3, "review_count": 1820, "distance_to_center_km": 0.5, "amenities": ["WiFi", "公共厨房", "洗衣房", "行李寄存"], "room_type": "四人间床位", "source": "美团"},
        {"hotel_id": "wh_h002", "name": "7天酒店·武汉武昌火车站店", "city": "武汉", "district": "武昌", "lat": 30.533, "lng": 114.315, "star_rating": 2, "price_per_night": 89, "review_score": 4.1, "review_count": 3500, "distance_to_center_km": 3.2, "amenities": ["WiFi", "24小时热水", "空调"], "room_type": "大床房", "source": "携程"},
        {"hotel_id": "wh_h003", "name": "如家商旅·武汉光谷店", "city": "武汉", "district": "光谷", "lat": 30.506, "lng": 114.421, "star_rating": 3, "price_per_night": 138, "review_score": 4.5, "review_count": 2100, "distance_to_center_km": 8.5, "amenities": ["WiFi", "早餐", "停车场", "洗衣服务"], "room_type": "标准间", "source": "携程"},
        {"hotel_id": "wh_h004", "name": "武汉万达嘉华酒店", "city": "武汉", "district": "楚河汉街", "lat": 30.553, "lng": 114.339, "star_rating": 5, "price_per_night": 588, "review_score": 4.8, "review_count": 890, "distance_to_center_km": 2.0, "amenities": ["WiFi", "游泳池", "健身房", "早餐", "停车场"], "room_type": "豪华大床房", "source": "携程"},
        {"hotel_id": "wh_h005", "name": "武汉粮道街青旅", "city": "武汉", "district": "粮道街", "lat": 30.548, "lng": 114.311, "star_rating": 1, "price_per_night": 35, "review_score": 4.0, "review_count": 650, "distance_to_center_km": 1.8, "amenities": ["WiFi", "公共厨房", "行李寄存"], "room_type": "六人间床位", "source": "美团"},
        {"hotel_id": "wh_h006", "name": "汉庭酒店·武汉户部巷店", "city": "武汉", "district": "户部巷", "lat": 30.547, "lng": 114.297, "star_rating": 2, "price_per_night": 108, "review_score": 4.2, "review_count": 4200, "distance_to_center_km": 1.2, "amenities": ["WiFi", "24小时热水", "空调", "早餐"], "room_type": "大床房", "source": "携程"},
    ],
    "北京": [
        {"hotel_id": "bj_h001", "name": "北京鼓楼青年旅舍", "city": "北京", "district": "鼓楼", "lat": 39.942, "lng": 116.394, "star_rating": 2, "price_per_night": 78, "review_score": 4.4, "review_count": 2300, "distance_to_center_km": 3.0, "amenities": ["WiFi", "公共厨房", "行李寄存", "自行车租赁"], "room_type": "四人间床位", "source": "美团"},
        {"hotel_id": "bj_h002", "name": "如家·北京前门店", "city": "北京", "district": "前门", "lat": 39.898, "lng": 116.397, "star_rating": 2, "price_per_night": 168, "review_score": 4.3, "review_count": 5200, "distance_to_center_km": 1.5, "amenities": ["WiFi", "24小时热水", "空调"], "room_type": "大床房", "source": "携程"},
    ],
    "上海": [
        {"hotel_id": "sh_h001", "name": "上海南京路青年旅舍", "city": "上海", "district": "南京路", "lat": 31.232, "lng": 121.473, "star_rating": 2, "price_per_night": 85, "review_score": 4.5, "review_count": 3100, "distance_to_center_km": 0.5, "amenities": ["WiFi", "公共厨房", "行李寄存"], "room_type": "四人间床位", "source": "美团"},
    ],
    "成都": [
        {"hotel_id": "cd_h001", "name": "成都宽窄巷子青旅", "city": "成都", "district": "宽窄巷子", "lat": 30.666, "lng": 104.049, "star_rating": 2, "price_per_night": 45, "review_score": 4.6, "review_count": 2800, "distance_to_center_km": 1.0, "amenities": ["WiFi", "公共厨房", "行李寄存", "桌游"], "room_type": "四人间床位", "source": "美团"},
    ],
}

_MOCK_TICKETS: dict[str, list[dict]] = {
    "武汉": [
        {"ticket_id": "wh_t001", "poi_name": "黄鹤楼", "city": "武汉", "original_price": 35, "discount_price": 17, "platform": "美团", "source": "美团", "tags": ["学生票", "需学生证"]},
        {"ticket_id": "wh_t002", "poi_name": "黄鹤楼", "city": "武汉", "original_price": 35, "discount_price": 32, "platform": "携程", "source": "携程", "tags": ["成人票", "快速入园"]},
        {"ticket_id": "wh_t003", "poi_name": "黄鹤楼", "city": "武汉", "original_price": 35, "discount_price": 30, "platform": "官方小程序", "source": "官方", "tags": ["成人票"]},
        {"ticket_id": "wh_t004", "poi_name": "古德寺", "city": "武汉", "original_price": 13, "discount_price": 8, "platform": "美团", "source": "美团", "tags": ["学生票"]},
        {"ticket_id": "wh_t005", "poi_name": "湖北省博物馆", "city": "武汉", "original_price": 0, "discount_price": 0, "platform": "官方预约", "source": "官方", "tags": ["免费", "需提前预约"]},
        {"ticket_id": "wh_t006", "poi_name": "武汉欢乐谷", "city": "武汉", "original_price": 200, "discount_price": 99, "platform": "美团", "source": "美团", "tags": ["学生票", "全天"]},
        {"ticket_id": "wh_t007", "poi_name": "武汉欢乐谷", "city": "武汉", "original_price": 200, "discount_price": 159, "platform": "携程", "source": "携程", "tags": ["成人票", "含夜场"]},
        {"ticket_id": "wh_t008", "poi_name": "东湖海洋世界", "city": "武汉", "original_price": 140, "discount_price": 70, "platform": "美团", "source": "美团", "tags": ["学生票"]},
        {"ticket_id": "wh_t009", "poi_name": "东湖海洋世界", "city": "武汉", "original_price": 140, "discount_price": 120, "platform": "携程", "source": "携程", "tags": ["成人票", "含表演"]},
    ],
    "北京": [
        {"ticket_id": "bj_t001", "poi_name": "故宫博物院", "city": "北京", "original_price": 60, "discount_price": 20, "platform": "官方小程序", "source": "官方", "tags": ["学生票", "需预约"]},
        {"ticket_id": "bj_t002", "poi_name": "故宫博物院", "city": "北京", "original_price": 60, "discount_price": 55, "platform": "携程", "source": "携程", "tags": ["成人票", "含电子讲解"]},
    ],
}


def _make_date(date_str: str, time_str: str) -> str:
    """Combine date and time into ISO-like string."""
    return f"{date_str} {time_str}"


class MockTravelProvider(AbstractTravelProvider):
    """Realistic mock data for development and demo."""

    name = "mock"

    def search_flights(
        self,
        from_city: str,
        to_city: str,
        date: str,
        budget: int | None = None,
    ) -> list[Flight]:
        key = f"{from_city}-{to_city}"
        reverse_key = f"{to_city}-{from_city}"
        raw_list = _MOCK_FLIGHTS.get(key) or _MOCK_FLIGHTS.get(reverse_key, [])

        flights = [
            Flight(
                airline=r["airline"],
                flight_no=r["flight_no"],
                departure_city=r["departure_city"],
                arrival_city=r["arrival_city"],
                departure_time=_make_date(date, r["departure_time"]),
                arrival_time=_make_date(date, r["arrival_time"]),
                duration_minutes=r["duration_minutes"],
                price=r["price"],
                discount=r["discount"],
                booking_url=f"https://flights.ctrip.com/booking/{r['flight_no'].lower()}",
                source=r["source"],
            )
            for r in raw_list
        ]

        if budget is not None:
            flights = [f for f in flights if f.price <= budget]

        return sorted(flights, key=lambda f: f.price)

    def search_trains(
        self,
        from_city: str,
        to_city: str,
        date: str,
        budget: int | None = None,
        prefer_type: str = "不限",
    ) -> list[Train]:
        key = f"{from_city}-{to_city}"
        reverse_key = f"{to_city}-{from_city}"
        raw_list = _MOCK_TRAINS.get(key) or _MOCK_TRAINS.get(reverse_key, [])

        trains = [
            Train(
                train_no=r["train_no"],
                train_type=r["train_type"],
                departure_city=r["departure_city"],
                arrival_city=r["arrival_city"],
                departure_time=_make_date(date, r["departure_time"]),
                arrival_time=_make_date(date, r["arrival_time"]),
                duration_minutes=r["duration_minutes"],
                second_class_price=r["second_class_price"],
                first_class_price=r["first_class_price"],
                booking_url=f"https://www.12306.cn/train/{r['train_no'].lower()}",
                source=r["source"],
            )
            for r in raw_list
        ]

        if prefer_type != "不限":
            trains = [t for t in trains if t.train_type == prefer_type]
        if budget is not None:
            trains = [t for t in trains if t.second_class_price <= budget]

        return sorted(trains, key=lambda t: t.second_class_price)

    def search_hotels(
        self,
        city: str,
        check_in: str,
        budget: int | None = None,
        min_rating: float = 3.0,
        prefer_type: str = "不限",
    ) -> list[Hotel]:
        raw_list = _MOCK_HOTELS.get(city, [])

        hotels = [
            Hotel(
                hotel_id=r["hotel_id"],
                name=r["name"],
                city=r["city"],
                district=r["district"],
                lat=r["lat"],
                lng=r["lng"],
                star_rating=r["star_rating"],
                price_per_night=r["price_per_night"],
                review_score=r["review_score"],
                review_count=r["review_count"],
                distance_to_center_km=r["distance_to_center_km"],
                amenities=r["amenities"],
                room_type=r["room_type"],
                booking_url=f"https://hotel.ctrip.com/{r['hotel_id']}",
                source=r["source"],
            )
            for r in raw_list
        ]

        if budget is not None:
            hotels = [h for h in hotels if h.price_per_night <= budget]
        if prefer_type == "青旅":
            hotels = [h for h in hotels if h.star_rating <= 2]
        elif prefer_type == "经济型":
            hotels = [h for h in hotels if 2 <= h.star_rating <= 3]
        elif prefer_type == "舒适型":
            hotels = [h for h in hotels if h.star_rating >= 3]
        hotels = [h for h in hotels if h.review_score >= min_rating]

        return sorted(hotels, key=lambda h: h.price_per_night)

    def search_tickets(
        self,
        city: str,
        poi_names: list[str] | None = None,
        budget: int | None = None,
    ) -> list[ScenicTicket]:
        raw_list = _MOCK_TICKETS.get(city, [])

        tickets = [
            ScenicTicket(
                ticket_id=r["ticket_id"],
                poi_name=r["poi_name"],
                city=r["city"],
                original_price=r["original_price"],
                discount_price=r["discount_price"],
                platform=r["platform"],
                booking_url=f"https://piao.ctrip.com/{r['ticket_id']}",
                source=r["source"],
                tags=r["tags"],
            )
            for r in raw_list
        ]

        if poi_names:
            tickets = [t for t in tickets if any(name in t.poi_name for name in poi_names)]
        if budget is not None:
            tickets = [t for t in tickets if t.discount_price <= budget]

        return sorted(tickets, key=lambda t: t.discount_price)
