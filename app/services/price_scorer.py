"""Price-performance scoring algorithm for travel options."""

from __future__ import annotations

from app.models.schemas import (
    BookingRecommendation,
    Flight,
    Hotel,
    ScenicTicket,
    Train,
)


def _price_score(price: int, budget: int | None, budget_ratio: float) -> float:
    """Score price component: within budget = high, exceeding = tapering."""
    if price == 0:
        return 40.0  # free items get full price score
    if budget is None or budget == 0:
        return 20.0  # no budget specified → neutral
    ratio = price / budget
    if ratio <= budget_ratio:
        return 40.0
    if ratio <= budget_ratio * 1.5:
        return 30.0
    if ratio <= budget_ratio * 2:
        return 18.0
    return max(0, 40.0 - (ratio - budget_ratio) * 20)


def score_flight(flight: Flight, budget: int | None = None) -> BookingRecommendation:
    price = flight.price
    duration = flight.duration_minutes

    # Price (40%): flight budget typical share is ~30% of total
    price_sc = _price_score(price, budget, 0.30)

    # Convenience (20%): shorter is better; penalize late-night
    if duration <= 120:
        conv_sc = 20.0
    elif duration <= 180:
        conv_sc = 15.0
    else:
        conv_sc = 10.0
    # Red-eye penalty
    dep_hour = int(flight.departure_time.split(" ")[1].split(":")[0]) if " " in flight.departure_time else 8
    if 0 <= dep_hour < 6:
        conv_sc -= 5

    # Rating proxy (20%): use airline reputation
    top_airlines = {"中国国航", "南方航空", "东方航空", "海南航空", "深圳航空", "四川航空"}
    rating_sc = 18.0 if flight.airline in top_airlines else 12.0

    # Discount (20%): bigger discount = higher score
    discount = flight.discount if flight.discount > 0 else 1.0
    discount_sc = max(0, (1.0 - discount) * 60 + 5)

    total = price_sc + conv_sc + rating_sc + discount_sc
    breakdown = {
        "price": round(price_sc, 1),
        "convenience": round(conv_sc, 1),
        "rating": round(rating_sc, 1),
        "discount": round(discount_sc, 1),
    }

    return BookingRecommendation(
        option_type="flight",
        option=flight,
        score=round(min(100, total), 1),
        score_breakdown=breakdown,
        recommendation_reason=_flight_reason(price_sc, conv_sc, discount_sc, flight),
    )


def score_train(train: Train, budget: int | None = None) -> BookingRecommendation:
    price = train.second_class_price
    duration = train.duration_minutes
    train_type = train.train_type

    # Price (40%)
    price_sc = _price_score(price, budget, 0.25)

    # Convenience (20%): shorter duration + type bonus
    if duration <= 180:
        conv_sc = 20.0
    elif duration <= 360:
        conv_sc = 15.0
    elif duration <= 600:
        conv_sc = 10.0
    else:
        conv_sc = 5.0

    if train_type == "高铁":
        conv_sc += 2
    elif train_type == "普快":
        conv_sc -= 2

    # Rating proxy (20%): train type
    type_scores = {"高铁": 18, "动车": 16, "特快": 10, "普快": 8}
    rating_sc = type_scores.get(train_type, 10)

    # Discount (20%): price gap between first/second class as "discount"
    if train.first_class_price > 0:
        discount = train.second_class_price / train.first_class_price
    else:
        discount = 0.8
    discount_sc = max(0, (1.0 - discount) * 60 + 5)

    total = price_sc + conv_sc + rating_sc + discount_sc
    breakdown = {
        "price": round(price_sc, 1),
        "convenience": round(conv_sc, 1),
        "rating": round(rating_sc, 1),
        "discount": round(discount_sc, 1),
    }

    return BookingRecommendation(
        option_type="train",
        option=train,
        score=round(min(100, total), 1),
        score_breakdown=breakdown,
        recommendation_reason=_train_reason(price_sc, conv_sc, train),
    )


def score_hotel(hotel: Hotel, budget: int | None = None) -> BookingRecommendation:
    price = hotel.price_per_night

    # Price (40%)
    price_sc = _price_score(price, budget, 0.40)

    # Convenience (20%): closer to center = better
    dist = hotel.distance_to_center_km
    if dist <= 1.0:
        conv_sc = 20.0
    elif dist <= 3.0:
        conv_sc = 16.0
    elif dist <= 6.0:
        conv_sc = 10.0
    else:
        conv_sc = 5.0

    # Rating (20%): review_score / 5 * 20
    rating_sc = min(20, (hotel.review_score / 5.0) * 20)

    # Discount (20%): star_rating vs price as value proxy
    expected_price = hotel.star_rating * 80
    if expected_price > 0:
        value_ratio = price / expected_price
        discount_sc = max(0, min(20, (1.0 - value_ratio) * 40 + 10))
    else:
        discount_sc = 10

    total = price_sc + conv_sc + rating_sc + discount_sc
    breakdown = {
        "price": round(price_sc, 1),
        "convenience": round(conv_sc, 1),
        "rating": round(rating_sc, 1),
        "discount": round(discount_sc, 1),
    }

    return BookingRecommendation(
        option_type="hotel",
        option=hotel,
        score=round(min(100, total), 1),
        score_breakdown=breakdown,
        recommendation_reason=_hotel_reason(price_sc, rating_sc, hotel),
    )


def score_ticket(ticket: ScenicTicket, budget: int | None = None) -> BookingRecommendation:
    price = ticket.discount_price
    original = ticket.original_price

    # Price (40%)
    price_sc = _price_score(price, budget, 0.15)

    # Convenience (20%): tags-based
    tags = ticket.tags
    conv_sc = 10.0
    if "免费" in tags:
        conv_sc = 20.0
    if "快速入园" in tags or "快速通道" in tags:
        conv_sc += 5
    if "学生票" in tags:
        conv_sc += 3
    if "含表演" in tags or "含电子讲解" in tags:
        conv_sc += 3
    conv_sc = min(20, conv_sc)

    # Rating proxy (20%): platform reputation
    platform_scores = {"美团": 18, "携程": 17, "官方": 20, "官方小程序": 20, "官方预约": 20}
    rating_sc = platform_scores.get(ticket.platform, 10)

    # Discount (20%): actual discount rate
    if original > 0:
        discount_rate = price / original
        discount_sc = max(0, (1.0 - discount_rate) * 40 + 5)
    else:
        discount_sc = 20.0  # free = full marks

    total = price_sc + conv_sc + rating_sc + discount_sc
    breakdown = {
        "price": round(price_sc, 1),
        "convenience": round(conv_sc, 1),
        "rating": round(rating_sc, 1),
        "discount": round(discount_sc, 1),
    }

    return BookingRecommendation(
        option_type="ticket",
        option=ticket,
        score=round(min(100, total), 1),
        score_breakdown=breakdown,
        recommendation_reason=_ticket_reason(price_sc, discount_sc, ticket),
    )


def score_options(
    items: list,
    budget: int | None = None,
) -> list[BookingRecommendation]:
    """Score a mixed list of travel options and return sorted recommendations."""
    results: list[BookingRecommendation] = []

    for item in items:
        if isinstance(item, Flight):
            results.append(score_flight(item, budget))
        elif isinstance(item, Train):
            results.append(score_train(item, budget))
        elif isinstance(item, Hotel):
            results.append(score_hotel(item, budget))
        elif isinstance(item, ScenicTicket):
            results.append(score_ticket(item, budget))

    return sorted(results, key=lambda r: r.score, reverse=True)


# ---------------------------------------------------------------------------
# Human-readable reason strings
# ---------------------------------------------------------------------------


def _flight_reason(price_sc: float, conv_sc: float, discount_sc: float, f: Flight) -> str:
    parts = []
    if price_sc >= 35:
        parts.append("价格极低")
    elif price_sc >= 25:
        parts.append("价格合理")
    if conv_sc >= 18:
        parts.append("时段优秀")
    if discount_sc >= 18:
        parts.append(f"折扣力度大({f.discount:.0%})")
    if f.duration_minutes <= 120:
        parts.append("飞行时间短")
    return "，".join(parts) if parts else "综合表现均衡"


def _train_reason(price_sc: float, conv_sc: float, t: Train) -> str:
    parts = []
    if price_sc >= 35:
        parts.append("票价极低")
    elif price_sc >= 25:
        parts.append("票价合理")
    if t.train_type == "高铁" and conv_sc >= 18:
        parts.append("高铁快捷")
    if t.duration_minutes <= 180:
        parts.append("用时短")
    if t.train_type != "高铁" and price_sc >= 30:
        parts.append(f"性价比之选（{t.train_type}）")
    return "，".join(parts) if parts else "综合表现均衡"


def _hotel_reason(price_sc: float, rating_sc: float, h: Hotel) -> str:
    parts = []
    if price_sc >= 35:
        parts.append("价格极低")
    elif price_sc >= 25:
        parts.append("价格实惠")
    if rating_sc >= 18:
        parts.append(f"好评如潮({h.review_score}分)")
    if h.distance_to_center_km <= 1.0:
        parts.append("市中心核心位置")
    if h.distance_to_center_km <= 3.0:
        parts.append("交通便利")
    if h.amenities and len(h.amenities) >= 4:
        parts.append("设施齐全")
    return "，".join(parts) if parts else "综合表现均衡"


def _ticket_reason(price_sc: float, discount_sc: float, t: ScenicTicket) -> str:
    parts = []
    if t.discount_price == 0:
        parts.append("完全免费")
    elif price_sc >= 35:
        parts.append("价格极低")
    if discount_sc >= 18:
        parts.append(f"比原价省{t.original_price - t.discount_price}元")
    if "学生票" in t.tags:
        parts.append("学生专享优惠")
    if "快速入园" in t.tags or "快速通道" in t.tags:
        parts.append("免排队")
    return "，".join(parts) if parts else "综合表现均衡"
