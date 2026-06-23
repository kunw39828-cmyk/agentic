"""Conversation state helpers for multi-turn chat memory."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from app.city_detection import detect_city_from_text
from app.data.mongo_store import load_conversation_state, save_conversation_state
from app.data.poi_loader import list_supported_cities, normalize_city_name

SESSION_DIR = Path(__file__).resolve().parents[2] / "output" / "sessions"

FREE_KEYWORDS = ("免费", "穷游", "省钱", "便宜", "低预算", "性价比")
PHOTO_KEYWORDS = ("出片", "拍照", "摄影", "打卡", "小红书", "拍照好看")
FOOD_KEYWORDS = ("美食", "好吃", "小吃", "夜宵", "咖啡", "吃饭", "干饭")
HISTORY_KEYWORDS = ("历史", "博物馆", "人文", "古迹", "老建筑")
NATURE_KEYWORDS = ("自然", "公园", "湖", "绿道", "江边", "日落", "风景")
ART_KEYWORDS = ("文艺", "展览", "书店", "艺术", "街区", "市集")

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
    "杭城": "杭州",
}

PLAN_REQUEST_KEYWORDS = (
    "帮我规划",
    "帮我安排",
    "规划一个",
    "安排一个",
    "来一条",
    "做一条",
    "出路线",
    "出路书",
    "做攻略",
    "行程",
    "路线",
    "一日游",
    "两日游",
    "三日游",
    "开始规划",
    "开始吧",
)

PLAN_CONFIRM_KEYWORDS = (
    "那就",
    "就这样",
    "可以",
    "好的",
    "行",
    "开始吧",
    "出发",
)

INTEREST_KEYWORDS = {
    "出片": PHOTO_KEYWORDS,
    "美食": FOOD_KEYWORDS,
    "历史": HISTORY_KEYWORDS,
    "自然": NATURE_KEYWORDS,
    "文艺": ART_KEYWORDS,
    "免费": FREE_KEYWORDS,
}

TRAVEL_REQUEST_KEYWORDS = (
    "穷游",
    "旅游",
    "旅行",
    "一日游",
    "两日游",
    "三日游",
    "四日游",
    "玩",
    "路线",
    "规划",
    "攻略",
    "景点",
    "出片",
    "美食",
    "预算",
)

PACKING_KEYWORDS = (
    "行李",
    "清单",
    "打包",
    "带什么",
    "带些啥",
    "要带什么",
    "收拾东西",
)

TRANSPORT_KEYWORDS = (
    "机票", "飞机", "航班", "飞", "坐飞机",
    "火车", "高铁", "动车", "硬座", "硬卧", "火车票", "坐火车",
)

HOTEL_KEYWORDS = (
    "住", "酒店", "青旅", "民宿", "住宿", "过夜", "房间", "住哪里",
    "住在", "订房", "开房",
)


@dataclass
class ConversationState:
    """Structured memory collected from prior turns."""

    city: str = "武汉"
    origin_city: str | None = None  # 出发城市（跨城场景）
    days: int | None = None
    travel_date: str | None = None  # 出行日期 YYYY-MM-DD
    budget: int | None = None
    interests: list[str] = field(default_factory=list)
    group_size: int | None = None
    prefer_free: bool = False
    need_transport: bool = False  # 需要查跨城交通
    transport_type: str = "any"   # flight / train / any
    need_hotel: bool = False      # 需要查酒店
    hotel_budget_per_night: int | None = None
    ready_to_plan: bool = False
    turn_count: int = 0

    def update_from_text(self, text: str) -> None:
        self.turn_count += 1

        budget = _extract_budget(text)
        if budget is not None:
            self.budget = budget

        city = detect_city_from_text(text) or _extract_city(text)
        if city:
            # 如果第一次出现城市且不等于当前目的地，可能是出发城市
            if self.city == "武汉" and not self.origin_city and city != self.city:
                self.origin_city = self.city
                self.city = city
            elif city != self.city and not self.origin_city:
                self.origin_city = self.city
                self.city = city
            else:
                self.city = city

        # 检测出发城市（明显的出发措辞）
        origin = _extract_origin_city(text)
        if origin:
            self.origin_city = origin
            self.need_transport = True

        days = _extract_days(text)
        if days is not None:
            self.days = days

        # 多日游自动触发住宿需求
        if self.days and self.days >= 2:
            self.need_hotel = True

        # 跨城自动触发交通需求
        if self.origin_city and self.origin_city != self.city:
            self.need_transport = True

        group_size = _extract_group_size(text)
        if group_size is not None:
            self.group_size = group_size

        for tag, keywords in INTEREST_KEYWORDS.items():
            if any(keyword in text for keyword in keywords) and tag not in self.interests:
                self.interests.append(tag)

        if any(keyword in text for keyword in FREE_KEYWORDS):
            self.prefer_free = True
            if "免费" not in self.interests:
                self.interests.append("免费")

        # 交通类型检测
        if any(kw in text for kw in ("机票", "飞机", "航班", "飞")):
            self.transport_type = "flight"
            self.need_transport = True
        if any(kw in text for kw in ("火车", "高铁", "动车", "硬座", "硬卧", "火车票")):
            self.transport_type = "train"
            self.need_transport = True

        # 住宿需求检测
        if any(kw in text for kw in HOTEL_KEYWORDS):
            self.need_hotel = True
            hotel_budget = _extract_hotel_budget(text)
            if hotel_budget is not None:
                self.hotel_budget_per_night = hotel_budget

        # 日期检测
        date = _extract_travel_date(text)
        if date is not None:
            self.travel_date = date

        if wants_plan(text) and self.is_ready():
            self.ready_to_plan = True

    def missing_fields(self) -> list[str]:
        missing: list[str] = []
        if self.budget is None:
            missing.append("budget")
        if not self.interests:
            missing.append("interests")
        return missing

    def is_ready(self) -> bool:
        return self.budget is not None and bool(self.interests) and bool(self.city)

    def to_context_note(self) -> str:
        parts: list[str] = []
        if self.origin_city:
            parts.append(f"出发：{self.origin_city}")
        if self.city:
            parts.append(f"目的地：{self.city}")
        if self.days is not None:
            parts.append(f"天数：{self.days} 天")
        if self.travel_date:
            parts.append(f"日期：{self.travel_date}")
        if self.budget is not None:
            parts.append(f"预算：{self.budget} 元")
        if self.interests:
            parts.append(f"偏好：{'、'.join(self.interests)}")
        if self.group_size is not None:
            parts.append(f"人数：{self.group_size}")
        if self.prefer_free:
            parts.append("倾向：尽量免费或高性价比")
        if self.need_transport:
            transport_label = "飞机" if self.transport_type == "flight" else "火车" if self.transport_type == "train" else "待定"
            parts.append(f"交通：{transport_label}")
        if self.need_hotel:
            parts.append("需要住宿")
        return "；".join(parts)

    def to_plan_query(self) -> str:
        interest_text = "、".join(self.interests) or "出片、美食"
        free_text = "，尽量免费" if self.prefer_free else ""
        days = self.days or 1
        day_text = "一日游" if days == 1 else f"{days}日游"
        group_size = self.group_size or 1
        origin_part = f"从{self.origin_city}出发，" if self.origin_city else ""
        return f"{origin_part}{self.budget}元{self.city}{day_text}，想要{interest_text}{free_text}，{group_size}人"

    def as_public_dict(self) -> dict[str, object]:
        return {
            "city": self.city,
            "origin_city": self.origin_city,
            "days": self.days,
            "travel_date": self.travel_date,
            "budget": self.budget,
            "interests": list(self.interests),
            "group_size": self.group_size,
            "prefer_free": self.prefer_free,
            "need_transport": self.need_transport,
            "transport_type": self.transport_type,
            "need_hotel": self.need_hotel,
            "hotel_budget_per_night": self.hotel_budget_per_night,
            "ready_to_plan": self.ready_to_plan,
            "turn_count": self.turn_count,
        }


def _extract_budget(text: str) -> int | None:
    patterns = (
        re.compile(r"预算\s*[:：]?\s*(\d+)\s*(?:块|元|r|R)?"),
        re.compile(r"(\d+)\s*(?:块|元|r|R)(?:左右|以内|以下|上下)?"),
    )
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            return int(match.group(1))
    return None


def _extract_group_size(text: str) -> int | None:
    if any(
        keyword in text
        for keyword in (
            "情侣",
            "两个人",
            "两人",
            "我们俩",
            "我俩",
            "和对象",
            "和女朋友",
            "和男朋友",
            "闺蜜",
            "朋友两人",
        )
    ):
        return 2
    match = re.search(r"(\d+)\s*人", text)
    if match:
        return max(1, int(match.group(1)))
    named_groups = {
        "一个人": 1,
        "单人": 1,
        "独自": 1,
        "自己去": 1,
        "一个人去": 1,
        "三个人": 3,
        "三人": 3,
        "一家三口": 3,
        "四个人": 4,
        "四人": 4,
    }
    for phrase, size in named_groups.items():
        if phrase in text:
            return size
    return None


def _extract_days(text: str) -> int | None:
    numeral_map = {
        "一": 1,
        "二": 2,
        "两": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
    }
    match = re.search(r"(\d+)\s*(?:天|日)(?:游|玩)?", text)
    if match:
        return max(1, int(match.group(1)))
    match = re.search(r"([一二两三四五六七])\s*(?:天|日)(?:游|玩)?", text)
    if match:
        return numeral_map[match.group(1)]
    if "一日游" in text:
        return 1
    if "两日游" in text:
        return 2
    if "三日游" in text:
        return 3
    if any(keyword in text for keyword in ("当天来回", "当天往返", "一天", "今日", "今天")):
        return 1
    if "周末" in text:
        return 1
    return None


def _extract_city(text: str) -> str | None:
    supported = list_supported_cities()
    for city in supported:
        if city in text:
            return city
    for alias, city in CITY_ALIASES.items():
        if alias in text and city in supported:
            return city
    match = re.search(r"去([一-龥]{2,6})(?:玩|旅游|旅行|一日游|两日游)", text)
    if match:
        candidate = normalize_city_name(match.group(1))
        if candidate in supported:
            return candidate
    return None


def _extract_origin_city(text: str) -> str | None:
    """Detect origin city from departure phrases like '从北京出发', '北京去武汉'.

    Uses SUPPORTED_CITY_ALIASES for origin recognition (more permissive than
    destination cities, since origin doesn't need local POI data).
    """
    from app.data.poi_loader import SUPPORTED_CITY_ALIASES

    valid_cities = set(SUPPORTED_CITY_ALIASES.keys()) | set(SUPPORTED_CITY_ALIASES.values())

    patterns = (
        re.compile(r"从([一-龥]{2,4}?)(?:出发|去|到|飞|坐火车|坐高铁)"),
        re.compile(r"([一-龥]{2,4}?)(?:出发|飞|去)(?:到|往)([一-龥]{2,6})"),
        re.compile(r"([一-龥]{2,4}?)(?:坐高铁|坐火车|坐动车)(?:到|去|往)([一-龥]{2,6})"),
    )
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            candidate = normalize_city_name(match.group(1))
            if candidate in valid_cities:
                return candidate
    # "北京去武汉" or "广州飞武汉" pattern — non-greedy city capture
    match = re.search(r"(?:从)?([一-龥]{2,4}?)(?:去|到|飞|往)\s*([一-龥]{2,6})", text)
    if match:
        candidate = normalize_city_name(match.group(1))
        if candidate in valid_cities:
            return candidate
    return None


def _extract_hotel_budget(text: str) -> int | None:
    """Extract per-night hotel budget from phrases like '一晚不超过80', '住100以内'."""
    patterns = (
        re.compile(r"(?:一晚|每晚|住宿).{0,4}(\d+)\s*(?:块|元|以内|以下)"),
        re.compile(r"(\d+)\s*(?:块|元).{0,4}(?:一晚|每晚|住)"),
        re.compile(r"住.{0,4}(\d+)\s*(?:块|元|以内|以下)"),
    )
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            return int(match.group(1))
    return None


def _extract_travel_date(text: str) -> str | None:
    """Extract travel date like '下周', '6月25号', '2026-06-25', '端午节'."""
    import datetime

    today = datetime.date.today()

    # ISO date: 2026-06-25
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"

    # Chinese date: 6月25号 / 6月25日
    match = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*(?:号|日)", text)
    if match:
        month, day = int(match.group(1)), int(match.group(2))
        year = today.year
        # If the date is earlier than today, assume next year
        try:
            target = datetime.date(year, month, day)
            if target < today:
                target = datetime.date(year + 1, month, day)
            return target.strftime("%Y-%m-%d")
        except ValueError:
            return None

    # Relative: 下周 / 明天 / 后天 / 大后天
    if "明天" in text:
        return (today + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    if "后天" in text:
        return (today + datetime.timedelta(days=2)).strftime("%Y-%m-%d")
    if "大后天" in text:
        return (today + datetime.timedelta(days=3)).strftime("%Y-%m-%d")
    if "下周" in text:
        days_until_monday = 7 - today.weekday()
        if days_until_monday == 7:
            days_until_monday = 0
        return (today + datetime.timedelta(days=days_until_monday + 1)).strftime("%Y-%m-%d")
    if "这周末" in text or "周末" in text:
        days_until_saturday = 5 - today.weekday()
        if days_until_saturday <= 0:
            days_until_saturday += 7
        return (today + datetime.timedelta(days=days_until_saturday)).strftime("%Y-%m-%d")

    return None


def wants_plan(text: str) -> bool:
    if is_packing_request(text):
        return False
    return any(keyword in text for keyword in PLAN_REQUEST_KEYWORDS)


def confirms_plan(text: str) -> bool:
    return any(keyword in text for keyword in PLAN_CONFIRM_KEYWORDS)


def needs_followup(state: ConversationState, text: str) -> bool:
    if is_packing_request(text):
        return False
    if state.is_ready():
        return False
    if wants_plan(text):
        return True
    if any(keyword in text for keyword in TRAVEL_REQUEST_KEYWORDS):
        return True
    # If the user needs transport but hasn't told us a date yet, prompt for it
    if state.need_transport and not state.travel_date:
        return True
    return state.budget is not None or bool(state.interests)


def build_followup_prompt(state: ConversationState) -> str:
    context = state.to_context_note()
    opening = f"我先记下了：{context}。" if context else "我先记下你的需求了。"
    missing = state.missing_fields()

    # Transport date is highest priority — can't search without it
    if state.need_transport and not state.travel_date:
        transport_label = "机票" if state.transport_type == "flight" else "火车票" if state.transport_type == "train" else "机票和火车票"
        return f"{opening}\n对了，你打算哪天出发？我得知道日期才能帮你查{transport_label}。"

    if missing == ["interests"]:
        return f"{opening}\n你更偏哪种路线？比如出片、美食、历史人文、自然散步，或者尽量免费。"
    if missing == ["budget", "interests"]:
        return (
            "先把两个关键信息告诉我，我就能顺着往下聊：\n"
            "1. 预算大概多少？\n"
            "2. 更偏出片、美食、历史、自然，还是尽量免费？"
        )
    if state.need_transport and not state.travel_date:
        return f"{opening}\n对了，你打算哪天出发？我得知道日期才能帮你查机票和火车票。"
    if "budget" in missing:
        return f"{opening}\n我还差预算。大概准备花多少？"
    return (
        f"{opening}\n"
        "如果你愿意，也可以继续补充人数、天数或出发地；"
        "不补的话我会按默认的一人、一日来继续规划。"
    )


def is_packing_request(text: str) -> bool:
    return any(keyword in text for keyword in PACKING_KEYWORDS)


def _state_path(session_id: str) -> Path:
    safe = "".join(char if char.isalnum() or char in "-_" else "_" for char in session_id)
    return SESSION_DIR / f"{safe}_chat.json"


def load_conversation(session_id: str) -> ConversationState:
    mongo_state = load_conversation_state(session_id)
    if mongo_state:
        return ConversationState(**mongo_state)
    path = _state_path(session_id)
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return ConversationState(**data)
    return ConversationState()


def save_conversation(session_id: str, state: ConversationState) -> None:
    payload = asdict(state)
    save_conversation_state(session_id, payload)
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    _state_path(session_id).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def opening_message(has_llm: bool) -> str:
    if has_llm:
        return (
            "像聊天一样告诉我你的需求就行。"
            "你可以直接说“100元武汉一日游，想出片和美食”，"
            "我会先记住预算和偏好，再接着往下规划。"
        )
    return (
        "现在是本地对话模式，不过我一样能先帮你记住预算、城市和偏好。"
        "等信息够了，你再说一句“帮我规划”就能继续。"
    )


def offline_reply(state: ConversationState, message: str) -> tuple[str, bool]:
    """Fallback dialogue when no LLM graph is available."""

    if wants_plan(message):
        if state.is_ready():
            state.ready_to_plan = True
            return (
                f"行，我已经记住了：{state.to_context_note()}。"
                "这就按这个条件给你出路线。"
            ), True
        return build_followup_prompt(state), False

    if state.is_ready():
        return (
            f"收到，我现在记住的是：{state.to_context_note()}。\n"
            "如果你想直接出路线，就说“帮我规划”或者“那就开始吧”；"
            "也可以继续补充想去的风格。"
        ), False

    return build_followup_prompt(state), False
