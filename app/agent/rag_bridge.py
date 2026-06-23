from __future__ import annotations

from typing import Any

from app.data.db import get_connection, init_database
from app.data.poi_loader import get_pois_by_city, normalize_city_name
from app.rag.store import RagChunkResult, search_rag

KNOWLEDGE_QUERY_KEYWORDS = (
    "门票",
    "票价",
    "学生票",
    "开放时间",
    "营业时间",
    "几点开门",
    "几点关门",
    "几点",
    "闭馆",
    "介绍",
    "历史",
    "人文",
    "适合",
    "出片",
    "拍照",
    "值得去",
    "值得玩吗",
    "怎么玩",
    "景点",
    "地方",
    "特色",
    "攻略",
)

PLAN_INTENT_KEYWORDS = (
    "帮我规划",
    "开始规划",
    "路线",
    "路书",
    "行程",
    "安排一下",
    "重新规划",
    "改规划",
)

PLAN_SIGNAL_KEYWORDS = (
    "预算",
    "块",
    "元",
    "一日游",
    "两日游",
    "三日游",
    "穷游",
    "路线",
    "行程",
)

PREFERENCE_SIGNAL_KEYWORDS = (
    "出片",
    "拍照",
    "美食",
    "小吃",
    "免费",
    "省钱",
    "历史",
    "自然",
    "文艺",
)

COMMUTE_HINT_KEYWORDS = ("多久", "多长时间", "怎么去", "过去", "通勤")
COMMUTE_ORIGIN_KEYWORDS = ("武汉东站", "武汉站", "汉口站", "武昌站", "天河机场")


def should_use_rag(message: str) -> bool:
    text = (message or "").strip()
    if not text:
        return False
    if any(keyword in text for keyword in PLAN_INTENT_KEYWORDS):
        return False
    if _looks_like_planning_request(text):
        return False
    if any(origin in text for origin in COMMUTE_ORIGIN_KEYWORDS) and any(
        keyword in text for keyword in COMMUTE_HINT_KEYWORDS
    ):
        return False
    return any(keyword in text for keyword in KNOWLEDGE_QUERY_KEYWORDS)


def _looks_like_planning_request(text: str) -> bool:
    signal_count = 0
    if any(keyword in text for keyword in PLAN_SIGNAL_KEYWORDS):
        signal_count += 1
    if any(keyword in text for keyword in PREFERENCE_SIGNAL_KEYWORDS):
        signal_count += 1
    if any(city in text for city in ("武汉", "北京", "上海", "广州", "深圳", "成都", "重庆", "杭州", "西安", "南京")):
        signal_count += 1
    return signal_count >= 2


def answer_with_rag(query: str, city_name: str | None = None, limit: int = 3) -> str | None:
    payload = search_knowledge_payload(query, city_name=city_name, limit=limit)
    return payload.get("answer")


def search_knowledge_payload(query: str, city_name: str | None = None, limit: int = 3) -> dict[str, Any]:
    normalized_city = normalize_city_name(city_name)
    city_code = _city_code_for_name(normalized_city)
    results = search_rag(query, city_code=city_code, limit=limit) if city_code else search_rag(query, limit=limit)
    if not results and city_code:
        results = search_rag(query, limit=limit)
    if not results:
        poi_name = _extract_explicit_poi_name(query, normalized_city)
        if poi_name:
            results = search_rag(poi_name, city_code=city_code, limit=limit) if city_code else search_rag(poi_name, limit=limit)
            if not results and city_code:
                results = search_rag(poi_name, limit=limit)

    return {
        "query": query,
        "city": normalized_city,
        "count": len(results),
        "results": [_result_to_dict(item) for item in results],
        "answer": _build_answer(results),
    }


def _city_code_for_name(city_name: str | None) -> str | None:
    if not city_name:
        return None
    init_database()
    with get_connection() as conn:
        row = conn.execute("SELECT code FROM cities WHERE name = ?", (city_name,)).fetchone()
    return row["code"] if row else None


def _result_to_dict(item: RagChunkResult) -> dict[str, Any]:
    return {
        "chunk_id": item.chunk_id,
        "document_id": item.document_id,
        "city_code": item.city_code,
        "title": item.title,
        "content": item.content,
        "score": item.score,
        "metadata": item.metadata,
    }


def _extract_explicit_poi_name(query: str, city_name: str | None) -> str | None:
    try:
        pois = get_pois_by_city(city_name or "武汉")
    except Exception:
        return None
    for poi in pois:
        if poi.name in query:
            return poi.name
    return None


def _build_answer(results: list[RagChunkResult]) -> str | None:
    if not results:
        return None

    top = results[0]
    metadata = top.metadata or {}
    if top.document_id.startswith("poi:"):
        return _build_poi_answer(top.title, top.content, metadata)
    return _build_general_answer(results)


def _build_poi_answer(title: str, content: str, metadata: dict[str, Any]) -> str:
    pieces: list[str] = [f"{title}："]
    category = metadata.get("category")
    city_name = metadata.get("city_name")
    if city_name and category:
        pieces.append(f"{city_name}的{category}")
    elif category:
        pieces.append(str(category))

    ticket_price = metadata.get("ticket_price")
    student_ticket = metadata.get("student_ticket")
    if ticket_price is not None:
        if int(ticket_price) == 0:
            pieces.append("门票免费")
        else:
            ticket_text = f"门票 {ticket_price} 元"
            if student_ticket is not None:
                ticket_text += f"，学生票 {student_ticket} 元"
            pieces.append(ticket_text)

    open_time = metadata.get("open_time")
    close_time = metadata.get("close_time")
    if open_time and close_time:
        pieces.append(f"开放时间 {open_time}-{close_time}")

    duration = metadata.get("duration_minutes")
    if duration:
        pieces.append(f"建议停留 {duration} 分钟")

    tags = metadata.get("tags") or []
    if tags:
        pieces.append(f"适合 { '、'.join(str(tag) for tag in tags[:3]) }")

    summary = _clip_text(content, 60)
    if summary:
        pieces.append(summary)

    return "，".join(pieces).rstrip("，") + "。"


def _build_general_answer(results: list[RagChunkResult]) -> str:
    snippets = [f"{item.title}：{_clip_text(item.content, 48)}" for item in results[:2]]
    return "根据本地知识库，" + "；".join(snippets) + "。"


def _clip_text(text: str, limit: int) -> str:
    compact = " ".join((text or "").split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"
