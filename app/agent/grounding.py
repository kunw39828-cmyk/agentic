from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import BaseMessage, ToolMessage


def grounded_reply_from_messages(messages: list[BaseMessage]) -> str | None:
    for message in reversed(messages):
        if not isinstance(message, ToolMessage):
            continue
        payload = _parse_payload(message.content)
        if not payload:
            continue
        reply = build_grounded_reply(payload)
        if reply:
            return reply
    return None


def build_grounded_reply(payload: dict[str, Any]) -> str | None:
    if not isinstance(payload, dict):
        return None
    if payload.get("error"):
        return str(payload["error"])
    if "origin" in payload and "target" in payload and "minutes" in payload:
        return _commute_reply(payload)
    if "answer" in payload and "results" in payload:
        return str(payload.get("answer") or "")
    if "stops" in payload:
        return _plan_reply(payload)
    if "pois" in payload and "count" in payload:
        return _poi_list_reply(payload)
    if "name" in payload and "category" in payload:
        return _poi_detail_reply(payload)
    if "passed" in payload and "summary" in payload:
        return _validation_reply(payload)
    # Booking search outputs (flights / trains / hotels / tickets / recommend)
    if "lvdaner_comment" in payload and ("options" in payload or "total_count" in payload):
        return _booking_reply(payload)
    return None


def _parse_payload(content: Any) -> dict[str, Any] | None:
    if isinstance(content, str):
        try:
            payload = json.loads(content)
        except json.JSONDecodeError:
            return None
        return payload if isinstance(payload, dict) else None
    return content if isinstance(content, dict) else None


def _plan_reply(payload: dict[str, Any]) -> str:
    stops = payload.get("stops") or []
    if not stops:
        return payload.get("summary") or "这次没排出可行路线，你可以换个预算、时段，或者告诉我更想去哪类地方。"

    total_cost = payload.get("total_cost", 0)
    ticket_cost = payload.get("ticket_cost", 0)
    transport_cost = payload.get("transport_cost", 0)
    food_estimate = payload.get("food_estimate", 0)
    highlight_parts = []
    for stop in stops[:4]:
        label = stop.get("name", "未命名站点")
        stop_time = stop.get("time")
        if stop_time:
            label = f"{label}（{stop_time}）"
        highlight_parts.append(label)

    lines = [
        (
            f"路线给你排好了：一共 {len(stops)} 站，预计总花费约 {total_cost} 元"
            f"（门票 {ticket_cost} 元、交通 {transport_cost} 元、餐饮预估 {food_estimate} 元）。"
        ),
        f"顺路走法是：{' -> '.join(highlight_parts)}。",
    ]

    validation = payload.get("validation") or {}
    issues = validation.get("issues") or []
    if issues:
        lines.append(f"小提醒：{issues[0].get('message', validation.get('summary', '这条线还需要再看一眼。'))}")

    lines.append("要换点、删一站、或者加一站，直接跟我说就行。")
    return "\n".join(lines)


def _poi_list_reply(payload: dict[str, Any]) -> str:
    pois = payload.get("pois") or []
    if not pois:
        return "当前没找到匹配的武汉点位。你可以换个关键词试试，比如“美食”“出片”或者“免费”。"

    samples = []
    for poi in pois[:5]:
        price = poi.get("student_ticket", 0)
        price_text = "免费" if price == 0 else f"学生票 {price} 元"
        samples.append(f"{poi.get('name', '未命名')}（{poi.get('category', '未知分类')}，{price_text}）")
    return f"我这边一共找到 {payload.get('count', len(pois))} 个武汉点位，先给你看几个：{'、'.join(samples)}。"


def _poi_detail_reply(payload: dict[str, Any]) -> str:
    price = payload.get("student_ticket", 0)
    price_text = "免费" if price == 0 else f"学生票 {price} 元"
    tags = payload.get("tags") or []
    tag_text = f"，适合 {', '.join(tags[:3])}" if tags else ""
    return (
        f"{payload.get('name', '这个点')}属于{payload.get('category', '未知分类')}，{price_text}，"
        f"建议停留 {payload.get('duration_minutes', 0)} 分钟{tag_text}。"
    )


def _validation_reply(payload: dict[str, Any]) -> str:
    issues = payload.get("issues") or []
    if not issues:
        return payload.get("summary") or "这版行程校验通过了。"
    key_messages = "；".join(issue.get("message", "有一项待确认") for issue in issues[:2])
    return f"{payload.get('summary', '这版行程有几点要注意。')} 重点是：{key_messages}。"


def _commute_reply(payload: dict[str, Any]) -> str:
    origin = payload.get("origin", "出发点")
    target = payload.get("target", "目的地")
    mode = payload.get("mode", "交通")
    minutes = payload.get("minutes", 0)
    distance = payload.get("distance_km", 0)
    cost = payload.get("cost", 0)
    detail = payload.get("detail", "")
    cost_text = "，基本不花钱" if not cost else f"，预计要 {cost} 元"
    return (
        f"你从{origin}过去到{target}，按现在这版大概 {minutes} 分钟，"
        f"{mode}，约 {distance} km{cost_text}。{detail}"
    )


def _booking_reply(payload: dict[str, Any]) -> str:
    """Format booking search results into a natural-language reply."""
    comment = payload.get("lvdaner_comment", "")
    options = payload.get("options") or []
    total = payload.get("total_count", len(options))
    best = payload.get("best_pick")

    if not options:
        return comment or "这次没搜到合适的结果，换个条件试试？"

    lines = [comment] if comment else []

    # Top 3 summary
    for i, opt in enumerate(options[:3], 1):
        opt_type = opt.get("type", "")
        rank = opt.get("rank", i)
        if opt_type == "flight":
            lines.append(
                f"  {rank}. {opt.get('airline', '')}{opt.get('flight_no', '')} "
                f"¥{opt.get('price', '?')} "
                f"{opt.get('departure', '')}→{opt.get('arrival', '')} "
                f"(评分{opt.get('score', '?')})"
            )
        elif opt_type == "train":
            lines.append(
                f"  {rank}. {opt.get('train_type', '')}{opt.get('train_no', '')} "
                f"二等座¥{opt.get('second_class_price', '?')} "
                f"(评分{opt.get('score', '?')})"
            )
        elif opt_type == "hotel":
            lines.append(
                f"  {rank}. {opt.get('name', '')} "
                f"¥{opt.get('price_per_night', '?')}/晚 "
                f"⭐{opt.get('review_score', '?')} "
                f"(评分{opt.get('score', '?')})"
            )
        elif opt_type == "ticket":
            lines.append(
                f"  {rank}. {opt.get('poi_name', '')} "
                f"¥{opt.get('discount_price', '?')}（原价¥{opt.get('original_price', '?')}）"
                f"{opt.get('platform', '')} "
                f"(评分{opt.get('score', '?')})"
            )

    # Best pick callout
    if best:
        reason = best.get("reason", "")
        if reason:
            lines.append(f"\n最推荐：{reason}")

    # Booking links hint
    links = [opt for opt in options[:3] if opt.get("booking_url")]
    if links:
        lines.append("\n预订链接已备好，点进去就能直接下单。")

    # Budget note for combined recommendations
    budget_note = payload.get("budget_note")
    if budget_note:
        lines.append(f"\n{budget_note}")

    # Recommendation plan (for recommend_best_booking)
    plan = payload.get("recommendation_plan")
    if plan:
        lines.append("\n推荐方案：")
        lines.extend(f"  {line}" for line in plan)
        estimate = payload.get("total_estimate")
        if estimate is not None:
            lines.append(f"  预估总花费：约 ¥{estimate}")

    return "\n".join(lines)
