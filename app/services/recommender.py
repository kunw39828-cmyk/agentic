"""Smart recommendation engine that combines multiple providers and scores."""

from __future__ import annotations

from app.models.schemas import (
    BookingRecommendation,
    Flight,
    Hotel,
    ScenicTicket,
    SearchResult,
    Train,
)
from app.services.price_scorer import score_options
from app.services.registry import get_provider


def recommend_best(
    query: str,
    from_city: str | None = None,
    to_city: str | None = None,
    date: str | None = None,
    budget: int | None = None,
    need_flight: bool = False,
    need_train: bool = False,
    need_hotel: bool = False,
    need_tickets: bool = False,
    prefer_train_type: str = "不限",
    prefer_hotel_type: str = "不限",
) -> SearchResult:
    """Orchestrate multi-source search, score everything, and return the best picks.

    Returns a SearchResult with all options sorted by score,
    plus a best_pick and a lvdaner-style comment.
    """
    provider = get_provider()
    all_recommendations: list[BookingRecommendation] = []

    if need_flight and from_city and to_city and date:
        flights = provider.search_flights(from_city, to_city, date, budget=budget)
        all_recommendations.extend(score_options(flights, budget=budget))

    if need_train and from_city and to_city and date:
        trains = provider.search_trains(
            from_city, to_city, date, budget=budget, prefer_type=prefer_train_type
        )
        all_recommendations.extend(score_options(trains, budget=budget))

    if need_hotel and to_city and date:
        hotels = provider.search_hotels(
            to_city, date, budget=budget, prefer_type=prefer_hotel_type
        )
        all_recommendations.extend(score_options(hotels, budget=budget))

    if need_tickets and to_city:
        tickets = provider.search_tickets(to_city, budget=budget)
        all_recommendations.extend(score_options(tickets, budget=budget))

    all_recommendations.sort(key=lambda r: r.score, reverse=True)

    best = all_recommendations[0] if all_recommendations else None

    return SearchResult(
        query=query,
        options=all_recommendations[:10],
        total_count=len(all_recommendations),
        best_pick=best,
        lvdaner_comment=_build_comment(all_recommendations, budget, from_city, to_city),
    )


def search_and_score_single(
    option_type: str,
    from_city: str | None = None,
    to_city: str | None = None,
    date: str | None = None,
    budget: int | None = None,
    prefer_type: str = "不限",
    poi_names: list[str] | None = None,
) -> SearchResult:
    """Search a single category (flight/train/hotel/ticket) and return scored results."""

    provider = get_provider()
    results: list = []

    if option_type == "flight" and from_city and to_city and date:
        results = provider.search_flights(from_city, to_city, date, budget=budget)
    elif option_type == "train" and from_city and to_city and date:
        results = provider.search_trains(from_city, to_city, date, budget=budget, prefer_type=prefer_type)
    elif option_type == "hotel" and to_city and date:
        results = provider.search_hotels(to_city, date, budget=budget, prefer_type=prefer_type)
    elif option_type == "ticket" and to_city:
        results = provider.search_tickets(to_city, poi_names=poi_names, budget=budget)

    recommendations = score_options(results, budget=budget)
    best = recommendations[0] if recommendations else None

    desc = {"flight": "机票", "train": "火车票", "hotel": "酒店", "ticket": "门票"}.get(option_type, option_type)

    return SearchResult(
        query=f"{to_city or ''}{desc}比价",
        options=recommendations[:10],
        total_count=len(recommendations),
        best_pick=best,
        lvdaner_comment=_single_comment(recommendations, desc, budget),
    )


def _build_comment(
    recommendations: list[BookingRecommendation],
    budget: int | None,
    from_city: str | None,
    to_city: str | None,
) -> str:
    if not recommendations:
        city_hint = f"{to_city}" if to_city else "目的地"
        return f"这次在{city_hint}没搜到合适的选项，要不换个日期或者放宽预算再试试？"

    best = recommendations[0]
    btype = best.option_type
    type_label = {"flight": "机票", "train": "火车票", "hotel": "酒店", "ticket": "门票"}.get(btype, btype)

    top3 = recommendations[:3]
    lines = [f"帮你找到了 {len(recommendations)} 个选项，Top 3 性价比最高的是："]
    for i, rec in enumerate(top3, 1):
        opt = rec.option
        if isinstance(opt, Flight):
            lines.append(f"  {i}. {opt.airline}{opt.flight_no}  ¥{opt.price}  {opt.departure_time}→{opt.arrival_time}  (评分{rec.score})")
        elif isinstance(opt, Train):
            lines.append(f"  {i}. {opt.train_type}{opt.train_no}  二等座¥{opt.second_class_price}  {opt.departure_time}→{opt.arrival_time}  (评分{rec.score})")
        elif isinstance(opt, Hotel):
            lines.append(f"  {i}. {opt.name}  ¥{opt.price_per_night}/晚  ⭐{opt.review_score}分  (评分{rec.score})")
        elif isinstance(opt, ScenicTicket):
            lines.append(f"  {i}. {opt.poi_name}  ¥{opt.discount_price}（原价¥{opt.original_price}）{opt.platform}  (评分{rec.score})")

    if budget:
        within_budget = sum(1 for r in recommendations if _option_price(r) <= budget)
        lines.append(f"\n其中 {within_budget} 个在预算 ¥{budget} 以内。{best.recommendation_reason}。")

    return "\n".join(lines)


def _single_comment(recommendations: list[BookingRecommendation], label: str, budget: int | None) -> str:
    if not recommendations:
        return f"没搜到符合条件的{label}，换个条件再试试？"

    best = recommendations[0]
    within_budget = sum(1 for r in recommendations if _option_price(r) <= budget) if budget else len(recommendations)
    budget_hint = f"，其中 {within_budget} 个在 ¥{budget} 以内" if budget and within_budget < len(recommendations) else ""

    lines = [f"搜到 {len(recommendations)} 个{label}选项{budget_hint}，帮你按性价比排好了："]
    for i, rec in enumerate(recommendations[:5], 1):
        opt = rec.option
        if isinstance(opt, Flight):
            budget_mark = " ✅预算内" if budget and opt.price <= budget else ""
            lines.append(f"  {i}. {opt.airline}{opt.flight_no} ¥{opt.price} {opt.departure_time}→{opt.arrival_time} 评分{rec.score}{budget_mark}")
        elif isinstance(opt, Train):
            budget_mark = " ✅预算内" if budget and opt.second_class_price <= budget else ""
            lines.append(f"  {i}. {opt.train_type}{opt.train_no} 二等座¥{opt.second_class_price} 评分{rec.score}{budget_mark}")
        elif isinstance(opt, Hotel):
            budget_mark = " ✅预算内" if budget and opt.price_per_night <= budget else ""
            lines.append(f"  {i}. {opt.name} ¥{opt.price_per_night}/晚 ⭐{opt.review_score} 评分{rec.score}{budget_mark}")
        elif isinstance(opt, ScenicTicket):
            budget_mark = " ✅预算内" if budget and opt.discount_price <= budget else ""
            lines.append(f"  {i}. {opt.poi_name} ¥{opt.discount_price}（原价¥{opt.original_price}）{opt.platform} 评分{rec.score}{budget_mark}")

    lines.append(f"\n最推荐：{best.recommendation_reason}")
    return "\n".join(lines)


def _option_price(rec: BookingRecommendation) -> int:
    opt = rec.option
    if isinstance(opt, Flight):
        return opt.price
    if isinstance(opt, Train):
        return opt.second_class_price
    if isinstance(opt, Hotel):
        return opt.price_per_night
    if isinstance(opt, ScenicTicket):
        return opt.discount_price
    return 0
