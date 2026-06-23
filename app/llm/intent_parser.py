"""旅行动机解析：自然语言 -> 结构化偏好。"""

import json
import re

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.agent.prompts import LVDANER_COMMENT_SYSTEM, LVDANER_PARSE_SYSTEM
from app.config import settings
from app.data.poi_loader import normalize_city_name
from app.models.schemas import TravelPreference

ALLOWED_INTERESTS = {"出片", "美食", "历史", "自然", "文艺", "网红", "免费"}
FREE_KEYWORDS = ("免费", "穷游", "省钱", "少花钱", "便宜")
GROUP_KEYWORDS = ("女朋友", "男朋友", "情侣", "两人", "闺蜜", "朋友一起")
WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
CITY_STOPWORDS = {"哪里", "哪个", "什么", "附近", "周边", "这里", "那里"}
INTEREST_KEYWORDS = {
    "出片": ("出片", "拍照", "摄影", "小红书", "打卡"),
    "美食": ("美食", "吃", "小吃", "热干面"),
    "历史": ("历史", "博物馆", "古迹"),
    "自然": ("自然", "东湖", "绿道", "凌波门"),
    "文艺": ("文艺", "咖啡", "昙华林"),
    "网红": ("网红",),
    "免费": FREE_KEYWORDS,
}


def _get_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.model_name,
        api_key=settings.openai_api_key,
        base_url=settings.openai_api_base,
        temperature=0,
    )


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text)
        text = re.sub(r"```$", "", text).strip()
    return json.loads(text)


def _extract_budget(query: str) -> int | None:
    patterns = (
        re.compile(r"预算\s*(\d+)"),
        re.compile(r"(\d+)\s*(?:块|元)"),
    )
    for pattern in patterns:
        match = pattern.search(query)
        if match:
            return int(match.group(1))
    return None


def _extract_weekday(query: str) -> int | None:
    for index, name in enumerate(WEEKDAY_NAMES):
        if name in query:
            return index
    return None


def _extract_group_size(query: str) -> int:
    return 2 if any(keyword in query for keyword in GROUP_KEYWORDS) else 1


def _extract_city(query: str) -> str | None:
    for alias in ("武汉", "江城"):
        if alias in query:
            return "武汉"

    patterns = (
        re.compile(r"(?:去|到|在|想去|准备去|打算去)([一-龥]{2,6})(?:市)?"),
        re.compile(r"([一-龥]{2,6})(?:市)?(?:一日游|两日游|三日游|旅游|旅行|穷游)"),
    )
    for pattern in patterns:
        match = pattern.search(query)
        if not match:
            continue
        candidate = match.group(1).strip("的")
        candidate = re.sub(r"(?:玩|逛|旅游|旅行|穷游|出片|美食).*?$", "", candidate)
        if 2 <= len(candidate) <= 6 and candidate not in CITY_STOPWORDS:
            return normalize_city_name(candidate)
    return None


def _normalize_interests(raw_interests: list[str] | None, query: str) -> list[str]:
    interests: list[str] = []
    for item in raw_interests or []:
        if item in ALLOWED_INTERESTS and item not in interests:
            interests.append(item)

    for name, keywords in INTEREST_KEYWORDS.items():
        if any(keyword in query for keyword in keywords) and name not in interests:
            interests.append(name)

    return interests or ["出片", "美食"]


def _sanitize_preference_data(data: dict, query: str) -> TravelPreference:
    cleaned = dict(data)
    cleaned["city"] = _extract_city(query) or normalize_city_name(cleaned.get("city")) or "武汉"

    budget = _extract_budget(query)
    cleaned["budget"] = budget if budget is not None else int(cleaned.get("budget") or 100)
    cleaned["travel_date_weekday"] = _extract_weekday(query)
    cleaned["group_size"] = _extract_group_size(query) or int(cleaned.get("group_size") or 1)
    cleaned["prefer_free"] = any(keyword in query for keyword in FREE_KEYWORDS) or bool(
        cleaned.get("prefer_free", False)
    )
    cleaned["interests"] = _normalize_interests(cleaned.get("interests"), query)
    cleaned["days"] = 1
    cleaned["raw_query"] = query
    return TravelPreference(**cleaned)


def _rule_based_parse(query: str) -> TravelPreference:
    """没有 API Key 时的规则兜底。"""
    budget = _extract_budget(query) or 100
    city = _extract_city(query) or "武汉"
    interests = _normalize_interests([], query)

    return TravelPreference(
        city=city,
        days=1,
        budget=budget,
        max_stamina=22,
        interests=interests,
        prefer_free=any(keyword in query for keyword in FREE_KEYWORDS),
        travel_date_weekday=_extract_weekday(query),
        group_size=_extract_group_size(query),
        raw_query=query,
        lvdaner_tone=f"收到，{budget}块预算，我来帮你排一版更稳的路线。",
    )


def parse_travel_intent(query: str) -> TravelPreference:
    if not settings.openai_api_key:
        return _rule_based_parse(query)

    llm = _get_llm()
    resp = llm.invoke(
        [
            SystemMessage(content=LVDANER_PARSE_SYSTEM),
            HumanMessage(content=query),
        ]
    )
    content = resp.content if isinstance(resp.content, str) else str(resp.content)
    try:
        data = _extract_json(content)
        return _sanitize_preference_data(data, query)
    except (json.JSONDecodeError, Exception):
        return _rule_based_parse(query)


def generate_lvdaner_comment(pref: TravelPreference, plan_summary: str, total_cost: int) -> str:
    if not settings.openai_api_key:
        if total_cost > pref.budget:
            return (
                f"这版路线要 {total_cost} 元，超了 {total_cost - pref.budget} 元。"
                "要不要我再帮你砍掉一站，压回预算里？"
            )
        return pref.lvdaner_tone or f"路线排好了，预计总花费 {total_cost} 元。"

    llm = _get_llm()
    resp = llm.invoke(
        [
            SystemMessage(content=LVDANER_COMMENT_SYSTEM),
            HumanMessage(
                content=(
                    f"用户需求：{pref.raw_query}\n"
                    f"预算：{pref.budget}\n"
                    f"实际花费：{total_cost}\n"
                    f"路线：{plan_summary}"
                )
            ),
        ]
    )
    return resp.content if isinstance(resp.content, str) else str(resp.content)
