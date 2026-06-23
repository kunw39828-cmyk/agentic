"""Tools exposed to the chat agent."""

from __future__ import annotations

import json
import re
from typing import Annotated

from langchain_core.tools import tool

from app.agent.conversation import load_conversation
from app.agent.rag_bridge import search_knowledge_payload
from app.agent.session_store import get_current_session, get_roadbook
from app.data.poi_loader import get_pois_by_city, load_wuhan_pois
from app.pipeline import run_lvdaner_pipeline, run_replan_pipeline
from app.agent.grounding import build_grounded_reply
from app.solver.transport import recommend_leg
from app.tools.amap_routes import get_best_route
from app.solver.validate import validate_schedule as do_validate_schedule
from app.tools.origin_lookup import find_origin_point, origin_to_poi


def _roadbook_payload(result) -> dict:
    stops = [
        {
            "name": stop.poi.name,
            "time": f"{stop.arrive_time}-{stop.leave_time}",
            "cost": stop.cost,
            "photo_score": stop.poi.photo_score,
            "transport_mode": stop.transport_mode,
            "transport_detail": stop.transport_detail,
            "transport_cost": stop.transport_cost,
        }
        for stop in result.plan.stops
    ]
    validation = None
    if result.validation:
        validation = {
            "passed": result.validation.passed,
            "summary": result.validation.summary,
            "issues": [issue.model_dump() for issue in result.validation.issues],
        }
    return {
        "comment": result.lvdaner_comment,
        "summary": result.plan.summary,
        "total_cost": result.plan.total_cost,
        "budget": result.preference.budget,
        "ticket_cost": result.plan.total_ticket_cost,
        "transport_cost": result.plan.transport_cost_total,
        "food_estimate": result.plan.estimated_food_cost,
        "route_guide": result.plan.route_guide,
        "solver_status": result.plan.solver_status,
        "stops": stops,
        "validation": validation,
        "image_path": result.image_path,
        "map_html_path": result.map_html_path,
        "map_image_path": result.map_image_path,
    }


def _current_city_name() -> str:
    previous = get_roadbook(get_current_session())
    if previous and previous.preference.city:
        return previous.preference.city
    state = load_conversation(get_current_session())
    return state.city or "武汉"


def _current_city_pois():
    return get_pois_by_city(_current_city_name())


@tool
def plan_roadbook(
    request: Annotated[str, "用户的旅行规划需求，原样传入"],
    generate_image: Annotated[bool, "是否生成路书长图"] = True,
) -> str:
    """Generate a one-day travel plan."""

    try:
        result = run_lvdaner_pipeline(
            request,
            generate_image=generate_image,
            session_id=get_current_session(),
        )
        return json.dumps(_roadbook_payload(result), ensure_ascii=False, indent=2)
    except ValueError as error:
        return json.dumps({"error": str(error)}, ensure_ascii=False)


@tool
def replan_roadbook(
    modification: Annotated[str, "对已有路书的修改指令"],
    generate_image: Annotated[bool, "是否重新生成路书长图"] = True,
) -> str:
    """Replan an existing roadbook."""

    try:
        result = run_replan_pipeline(
            modification,
            generate_image=generate_image,
            session_id=get_current_session(),
        )
        payload = _roadbook_payload(result)
        payload["modification"] = modification
        return json.dumps(payload, ensure_ascii=False, indent=2)
    except ValueError as error:
        return json.dumps({"error": str(error)}, ensure_ascii=False)


@tool
def validate_schedule(
    use_last_plan: Annotated[bool, "是否校验当前会话最近一次路书"] = True,
) -> str:
    """Validate the latest planned route."""

    if use_last_plan:
        previous = get_roadbook(get_current_session())
        if not previous:
            return json.dumps(
                {"error": "没有可校验的路书，请先调用 plan_roadbook"},
                ensure_ascii=False,
            )
        validation = do_validate_schedule(previous.plan, previous.preference)
    else:
        return json.dumps({"error": "请先生成路书"}, ensure_ascii=False)

    return json.dumps(validation.model_dump(), ensure_ascii=False, indent=2)


@tool
def list_wuhan_pois(
    keyword: Annotated[str, "搜索关键词，留空则返回全部"] = "",
) -> str:
    """List Wuhan POIs, optionally filtered by keyword."""

    try:
        city_name = _current_city_name()
        pois = _current_city_pois()
    except ValueError as error:
        return json.dumps({"error": str(error)}, ensure_ascii=False)
    if keyword.strip():
        keyword = keyword.strip()
        pois = [
            poi
            for poi in pois
            if keyword in poi.name
            or keyword in poi.category
            or any(keyword in tag for tag in poi.tags)
            or keyword in poi.description
        ]
    data = [
        {
            "name": poi.name,
            "category": poi.category,
            "student_ticket": poi.student_ticket,
            "photo_score": poi.photo_score,
            "duration_minutes": poi.duration_minutes,
            "closed_days": poi.closed_days,
            "tags": poi.tags,
        }
        for poi in pois
    ]
    return json.dumps({"city": city_name, "count": len(data), "pois": data}, ensure_ascii=False, indent=2)


@tool
def get_poi_detail(
    name: Annotated[str, "景点名称"],
) -> str:
    """Get detail for a single Wuhan POI."""

    for poi in load_wuhan_pois():
        if name in poi.name or poi.name in name:
            return json.dumps(poi.model_dump(), ensure_ascii=False, indent=2)
    return json.dumps(
        {"error": f"没找到{name}，当前仅支持武汉核心 POI。"},
        ensure_ascii=False,
    )


@tool
def search_city_knowledge(
    query: Annotated[str, "景点、票价、开放时间、适合玩法等知识问答"],
) -> str:
    """Search local RAG knowledge base for factual city and POI info."""

    payload = search_knowledge_payload(query, city_name="武汉", limit=3)
    if not payload.get("answer"):
        return json.dumps(
            {"error": "本地知识库里暂时没检索到足够可靠的信息，建议你换个更具体的问法。"},
            ensure_ascii=False,
        )
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _find_target_poi(target: str):
    target = target.strip()
    previous = get_roadbook(get_current_session())
    if previous and previous.plan.stops:
        if not target:
            return previous.plan.stops[0].poi
        for stop in previous.plan.stops:
            if target and (target in stop.poi.name or stop.poi.name in target):
                return stop.poi
        if any(keyword in target for keyword in ("路线", "第一站", "首站", "过去", "到那边")):
            return previous.plan.stops[0].poi

    for poi in load_wuhan_pois():
        if target and (target in poi.name or poi.name in target):
            return poi
    return None


def _find_explicit_target_in_request(request: str):
    previous = get_roadbook(get_current_session())
    if previous and previous.plan.stops:
        for stop in previous.plan.stops:
            if stop.poi.name in request:
                return stop.poi
    for poi in load_wuhan_pois():
        if poi.name in request:
            return poi
    return None


@tool
def estimate_commute(
    request: Annotated[str, "例如：我现在从武汉东站过去需要多久，或者从汉口站到黄鹤楼多久"],
) -> str:
    """Estimate commute time from a known origin to a target POI."""

    payload = estimate_commute_payload(request)
    return json.dumps(payload, ensure_ascii=False, indent=2)


def estimate_commute_payload(request: str) -> dict:
    """Return structured commute info for direct use outside the tool wrapper."""

    origin = find_origin_point(request)
    if not origin:
        return {
            "error": "我还没识别出你的出发点。你可以直接说“从武汉东站到黄鹤楼多久”或“我在汉口站，现在过去多久”。"
        }

    previous = get_roadbook(get_current_session())
    explicit_target = _find_explicit_target_in_request(request)
    if explicit_target is not None:
        target_poi = explicit_target
    elif previous and previous.plan.stops:
        target_poi = previous.plan.stops[0].poi
    else:
        target_name = ""
        match = re.search(r"(?:到|去|过去|前往)(.+?)(?:需要多久|多久|多长时间|要多久|怎么走)?$", request.strip())
        if match:
            target_name = match.group(1).strip("，。？? ")
            if target_name in {"", "那边", "那里", "这边", "需要多长时间", "需要多久", "多久", "多长时间"}:
                target_name = ""
        target_poi = _find_target_poi(target_name or request)
    if not target_poi:
        return {
            "error": "我识别到出发点了，但还没认出你要去的地方。你可以直接说“从武汉东站到黄鹤楼多久”。"
        }

    public_route = get_best_route(
        origin_lng=origin.lng,
        origin_lat=origin.lat,
        dest_lng=target_poi.lng,
        dest_lat=target_poi.lat,
        city=target_poi.city,
        prefer_mode="public_transit",
    )
    if public_route:
        return {
            "origin": origin.name,
            "target": target_poi.name,
            "mode": public_route.mode,
            "minutes": public_route.duration_minutes,
            "distance_km": public_route.distance_km,
            "cost": public_route.cost,
            "detail": public_route.detail,
        }

    origin_poi = origin_to_poi(origin)
    leg = recommend_leg(origin_poi, target_poi)
    return {
        "origin": origin.name,
        "target": target_poi.name,
        "mode": leg.mode,
        "minutes": leg.minutes,
        "distance_km": leg.distance_km,
        "cost": leg.cost,
        "detail": leg.detail,
    }


def estimate_commute_text(request: str) -> str:
    """Return a user-facing commute answer without going through the agent graph."""

    payload = estimate_commute_payload(request)
    return build_grounded_reply(payload) or payload.get("error", "这段通勤时间我刚刚没算出来，你再说一遍试试。")


# =============================================================================
# 机票 / 火车票 / 酒店 / 门票 比价工具
# =============================================================================


@tool
def search_flights(
    from_city: Annotated[str, "出发城市，例如北京"],
    to_city: Annotated[str, "到达城市，例如武汉"],
    date: Annotated[str, "出发日期 YYYY-MM-DD"],
    budget: Annotated[int, "机票预算上限（元），0 表示不限制"] = 0,
) -> str:
    """Search flights between two cities on a given date, sorted by price-performance."""

    from app.services.price_scorer import score_options
    from app.services.registry import get_provider

    provider = get_provider()
    flights = provider.search_flights(
        from_city=from_city,
        to_city=to_city,
        date=date,
        budget=budget if budget > 0 else None,
    )
    if not flights:
        return json.dumps(
            {
                "query": f"{from_city} → {to_city} 机票",
                "options": [],
                "total_count": 0,
                "best_pick": None,
                "lvdaner_comment": (
                    f"这趟{from_city}飞{to_city}的航线我暂时没搜到{('¥' + str(budget) + '以内') if budget else ''}的票，"
                    "要不换个日期或者看看火车？"
                ),
            },
            ensure_ascii=False,
            indent=2,
        )

    recommendations = score_options(flights, budget=budget if budget > 0 else None)
    best = recommendations[0]
    result = {
        "query": f"{from_city} → {to_city} 机票 ({date})",
        "options": [
            {
                "rank": i + 1,
                "type": "flight",
                "airline": rec.option.airline,
                "flight_no": rec.option.flight_no,
                "departure": rec.option.departure_time,
                "arrival": rec.option.arrival_time,
                "duration_minutes": rec.option.duration_minutes,
                "price": rec.option.price,
                "discount": rec.option.discount,
                "score": rec.score,
                "reason": rec.recommendation_reason,
                "booking_url": rec.option.booking_url,
                "source": rec.option.source,
            }
            for i, rec in enumerate(recommendations[:5])
        ],
        "total_count": len(recommendations),
        "best_pick": {
            "airline": best.option.airline,
            "flight_no": best.option.flight_no,
            "price": best.option.price,
            "score": best.score,
            "reason": best.recommendation_reason,
            "booking_url": best.option.booking_url,
        },
        "lvdaner_comment": (
            f"搜到 {len(recommendations)} 个航班，最推荐 {best.option.airline}{best.option.flight_no}，"
            f"¥{best.option.price}，{best.recommendation_reason}。"
        ),
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def search_trains(
    from_city: Annotated[str, "出发城市"],
    to_city: Annotated[str, "到达城市"],
    date: Annotated[str, "出发日期 YYYY-MM-DD"],
    prefer_type: Annotated[str, "偏好类型：高铁/动车/普快/不限"] = "不限",
    budget: Annotated[int, "预算上限（元），0 表示不限制"] = 0,
) -> str:
    """Search train tickets between two cities on a given date, sorted by price-performance."""

    from app.services.price_scorer import score_options
    from app.services.registry import get_provider

    provider = get_provider()
    trains = provider.search_trains(
        from_city=from_city,
        to_city=to_city,
        date=date,
        budget=budget if budget > 0 else None,
        prefer_type=prefer_type,
    )
    if not trains:
        return json.dumps(
            {
                "query": f"{from_city} → {to_city} 火车票",
                "options": [],
                "total_count": 0,
                "best_pick": None,
                "lvdaner_comment": (
                    f"这趟{from_city}到{to_city}的火车票我暂时没搜到{('¥' + str(budget) + '以内') if budget else ''}的，"
                    "换个日期试试？"
                ),
            },
            ensure_ascii=False,
            indent=2,
        )

    recommendations = score_options(trains, budget=budget if budget > 0 else None)
    best = recommendations[0]
    result = {
        "query": f"{from_city} → {to_city} 火车票 ({date})",
        "options": [
            {
                "rank": i + 1,
                "type": "train",
                "train_no": rec.option.train_no,
                "train_type": rec.option.train_type,
                "departure": rec.option.departure_time,
                "arrival": rec.option.arrival_time,
                "duration_minutes": rec.option.duration_minutes,
                "second_class_price": rec.option.second_class_price,
                "first_class_price": rec.option.first_class_price,
                "score": rec.score,
                "reason": rec.recommendation_reason,
                "booking_url": rec.option.booking_url,
                "source": rec.option.source,
            }
            for i, rec in enumerate(recommendations[:5])
        ],
        "total_count": len(recommendations),
        "best_pick": {
            "train_no": best.option.train_no,
            "train_type": best.option.train_type,
            "second_class_price": best.option.second_class_price,
            "score": best.score,
            "reason": best.recommendation_reason,
            "booking_url": best.option.booking_url,
        },
        "lvdaner_comment": (
            f"搜到 {len(recommendations)} 趟车，最推荐 {best.option.train_type}{best.option.train_no}，"
            f"二等座 ¥{best.option.second_class_price}，{best.recommendation_reason}。"
        ),
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def search_hotels(
    city: Annotated[str, "城市名称"],
    check_in: Annotated[str, "入住日期 YYYY-MM-DD"],
    budget_per_night: Annotated[int, "每晚预算（元），0 表示不限制"] = 0,
    prefer_type: Annotated[str, "偏好：青旅/经济型/舒适型/不限"] = "不限",
) -> str:
    """Search hotels in a city, sorted by price-performance score."""

    from app.services.price_scorer import score_options
    from app.services.registry import get_provider

    provider = get_provider()
    hotels = provider.search_hotels(
        city=city,
        check_in=check_in,
        budget=budget_per_night if budget_per_night > 0 else None,
        prefer_type=prefer_type,
    )
    if not hotels:
        return json.dumps(
            {
                "query": f"{city} 酒店",
                "options": [],
                "total_count": 0,
                "best_pick": None,
                "lvdaner_comment": (
                    f"{city}的{prefer_type if prefer_type != '不限' else ''}住宿我暂时没搜到"
                    f"{('¥' + str(budget_per_night) + '以内') if budget_per_night else ''}的，"
                    "放宽预算或者换个区域试试？"
                ),
            },
            ensure_ascii=False,
            indent=2,
        )

    recommendations = score_options(hotels, budget=budget_per_night if budget_per_night > 0 else None)
    best = recommendations[0]
    result = {
        "query": f"{city} 酒店 ({check_in})",
        "options": [
            {
                "rank": i + 1,
                "type": "hotel",
                "name": rec.option.name,
                "district": rec.option.district,
                "star_rating": rec.option.star_rating,
                "price_per_night": rec.option.price_per_night,
                "review_score": rec.option.review_score,
                "review_count": rec.option.review_count,
                "distance_to_center_km": rec.option.distance_to_center_km,
                "amenities": rec.option.amenities,
                "room_type": rec.option.room_type,
                "score": rec.score,
                "reason": rec.recommendation_reason,
                "booking_url": rec.option.booking_url,
                "source": rec.option.source,
            }
            for i, rec in enumerate(recommendations[:5])
        ],
        "total_count": len(recommendations),
        "best_pick": {
            "name": best.option.name,
            "price_per_night": best.option.price_per_night,
            "review_score": best.option.review_score,
            "score": best.score,
            "reason": best.recommendation_reason,
            "booking_url": best.option.booking_url,
        },
        "lvdaner_comment": (
            f"{city}搜到 {len(recommendations)} 家，最推荐 {best.option.name}，"
            f"¥{best.option.price_per_night}/晚，{best.recommendation_reason}。"
        ),
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def search_scenic_tickets(
    city: Annotated[str, "城市名称"],
    poi_names: Annotated[str, "景点名称，多个用逗号分隔，留空则返回全部"] = "",
) -> str:
    """Search discounted scenic spot tickets for a city, compare across platforms."""

    from app.services.price_scorer import score_options
    from app.services.registry import get_provider

    provider = get_provider()
    names_list = [n.strip() for n in poi_names.split(",") if n.strip()] if poi_names.strip() else None
    tickets = provider.search_tickets(city=city, poi_names=names_list)

    if not tickets:
        return json.dumps(
            {
                "query": f"{city} 景点门票",
                "options": [],
                "total_count": 0,
                "best_pick": None,
                "lvdaner_comment": f"{city}的优惠门票我暂时没搜到，可以换个城市或者直接到景区官方小程序看看。",
            },
            ensure_ascii=False,
            indent=2,
        )

    recommendations = score_options(tickets)
    best = recommendations[0]
    free_count = sum(1 for t in tickets if t.discount_price == 0)

    result = {
        "query": f"{city} 景点门票比价",
        "options": [
            {
                "rank": i + 1,
                "type": "ticket",
                "poi_name": rec.option.poi_name,
                "original_price": rec.option.original_price,
                "discount_price": rec.option.discount_price,
                "savings": rec.option.original_price - rec.option.discount_price,
                "platform": rec.option.platform,
                "tags": rec.option.tags,
                "score": rec.score,
                "reason": rec.recommendation_reason,
                "booking_url": rec.option.booking_url,
            }
            for i, rec in enumerate(recommendations[:8])
        ],
        "total_count": len(recommendations),
        "free_count": free_count,
        "best_pick": {
            "poi_name": best.option.poi_name,
            "discount_price": best.option.discount_price,
            "platform": best.option.platform,
            "score": best.score,
            "reason": best.recommendation_reason,
            "booking_url": best.option.booking_url,
        },
        "lvdaner_comment": (
            f"{city}搜到 {len(recommendations)} 种门票，其中 {free_count} 个免费！"
            f"最推荐 {best.option.poi_name} {best.option.platform}票 "
            f"¥{best.option.discount_price}（省{best.option.original_price - best.option.discount_price}元）。"
        ),
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def recommend_best_booking(
    query: Annotated[str, "用户的完整需求描述，用于综合比价推荐"],
    from_city: Annotated[str, "出发城市"] = "",
    to_city: Annotated[str, "目的地城市"] = "",
    date: Annotated[str, "出行日期 YYYY-MM-DD"] = "",
    budget: Annotated[int, "总预算（元）"] = 0,
    days: Annotated[int, "出行天数"] = 1,
) -> str:
    """One-click best-value recommendation: searches flights, trains, hotels, and tickets,
    scores everything, and returns the optimal combination."""

    from app.services.recommender import recommend_best as do_recommend

    need_transport = bool(from_city and to_city and from_city != to_city)
    need_hotel = days >= 2 or bool(to_city and from_city and from_city != to_city)
    need_tickets = bool(to_city)

    result = do_recommend(
        query=query,
        from_city=from_city if need_transport else None,
        to_city=to_city or None,
        date=date or None,
        budget=budget if budget > 0 else None,
        need_flight=need_transport,
        need_train=need_transport,
        need_hotel=need_hotel,
        need_tickets=need_tickets,
    )

    transport_options = [r for r in result.options if r.option_type in ("flight", "train")][:3]
    hotel_options = [r for r in result.options if r.option_type == "hotel"][:3]
    ticket_options = [r for r in result.options if r.option_type == "ticket"][:3]

    # Build a combined recommendation plan
    plan_parts = []
    total_estimate = 0

    if transport_options:
        best_transport = transport_options[0]
        opt = best_transport.option
        if isinstance(opt, Flight):
            plan_parts.append(f"✈️ 机票：{opt.airline}{opt.flight_no} ¥{opt.price}")
            total_estimate += opt.price
        elif isinstance(opt, Train):
            plan_parts.append(f"🚄 火车：{opt.train_type}{opt.train_no} 二等座 ¥{opt.second_class_price}")
            total_estimate += opt.second_class_price

    if hotel_options:
        best_hotel = hotel_options[0]
        hotel_cost = best_hotel.option.price_per_night * max(1, days - 1)
        plan_parts.append(f"🏨 住宿：{best_hotel.option.name} ¥{best_hotel.option.price_per_night}/晚 × {max(1, days - 1)}晚 = ¥{hotel_cost}")
        total_estimate += hotel_cost

    if ticket_options:
        ticket_total = sum(
            r.option.discount_price for r in ticket_options[:3] if not isinstance(r.option, (Flight, Train, Hotel))
        )
        plan_parts.append(f"🎫 门票：Top 3 景点合计约 ¥{ticket_total}")
        total_estimate += ticket_total

    food_estimate = 25 * days
    total_estimate += food_estimate

    budget_note = ""
    if budget > 0:
        remaining = budget - total_estimate
        if remaining >= 0:
            budget_note = f"在 ¥{budget} 预算内，还剩 ¥{remaining} 可以吃饭和零花。"
        else:
            budget_note = f"总花费约 ¥{total_estimate}，超出预算 ¥{budget} 约 ¥{abs(remaining)}，建议砍掉一些可选项目。"

    payload = {
        "query": query,
        "recommendation_plan": plan_parts,
        "total_estimate": total_estimate,
        "budget_note": budget_note,
        "transport_top3": [
            {
                "type": r.option_type,
                "detail": (
                    f"{r.option.airline}{r.option.flight_no} ¥{r.option.price}"
                    if isinstance(r.option, Flight)
                    else f"{r.option.train_type}{r.option.train_no} ¥{r.option.second_class_price}"
                ),
                "score": r.score,
                "reason": r.recommendation_reason,
                "booking_url": r.option.booking_url,
            }
            for r in transport_options
        ],
        "hotel_top3": [
            {
                "name": r.option.name,
                "price_per_night": r.option.price_per_night,
                "review_score": r.option.review_score,
                "score": r.score,
                "reason": r.recommendation_reason,
                "booking_url": r.option.booking_url,
            }
            for r in hotel_options
        ],
        "ticket_top3": [
            {
                "poi_name": r.option.poi_name,
                "discount_price": r.option.discount_price,
                "platform": r.option.platform,
                "score": r.score,
                "reason": r.recommendation_reason,
                "booking_url": r.option.booking_url,
            }
            for r in ticket_options
        ],
        "lvdaner_comment": result.lvdaner_comment,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


AGENT_TOOLS = [
    plan_roadbook,
    replan_roadbook,
    validate_schedule,
    list_wuhan_pois,
    get_poi_detail,
    search_city_knowledge,
    estimate_commute,
    search_flights,
    search_trains,
    search_hotels,
    search_scenic_tickets,
    recommend_best_booking,
]
