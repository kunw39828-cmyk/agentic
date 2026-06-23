from __future__ import annotations

import re

from app.data.poi_loader import normalize_city_name

CITY_STOPWORDS = {"哪里", "哪个", "什么", "附近", "周边", "这里", "那里"}
CITY_ALIASES = {
    "江城": "武汉",
    "帝都": "北京",
    "魔都": "上海",
    "羊城": "广州",
    "鹏城": "深圳",
    "蓉城": "成都",
    "山城": "重庆",
    "金陵": "南京",
    "长安": "西安",
}

COMMON_CITIES = (
    "青岛",
    "武汉",
    "北京",
    "上海",
    "广州",
    "深圳",
    "杭州",
    "南京",
    "成都",
    "重庆",
    "西安",
)


def detect_city_from_text(text: str) -> str | None:
    text = (text or "").strip()
    if not text:
        return None

    for alias, city in CITY_ALIASES.items():
        if alias in text:
            return city

    for city in COMMON_CITIES:
        if city in text:
            return city

    patterns = (
        re.compile(r"(?:去|到|在|想去|准备去|打算去|计划去|帮我规划|给我规划)?([一-龥]{2,8})(?:市)?(?:一日游|两日游|三日游|周末游|旅游|旅行|穷游|路线|攻略)"),
        re.compile(r"(?:去|到|在|想去|准备去|打算去|计划去)([一-龥]{2,8})(?:市)?"),
        re.compile(r"([一-龥]{2,8})市"),
    )
    for pattern in patterns:
        match = pattern.search(text)
        if not match:
            continue
        candidate = normalize_city_name(match.group(1).strip("的 "))
        candidate = re.sub(r"(一日游|两日游|三日游|周末游|旅游|旅行|穷游|路线|攻略|拍照|美食).*$", "", candidate)
        if 2 <= len(candidate) <= 6 and candidate not in CITY_STOPWORDS:
            return candidate
    return None
