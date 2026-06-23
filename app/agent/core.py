"""Core chat agent with memory-aware tool support."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from app.agent.conversation import (
    build_followup_prompt,
    ConversationState,
    confirms_plan,
    is_packing_request,
    load_conversation,
    needs_followup,
    offline_reply,
    opening_message,
    save_conversation,
    wants_plan,
)
from app.agent.grounding import build_grounded_reply, grounded_reply_from_messages
from app.agent.prompts import LVDANER_SYSTEM
from app.agent.rag_bridge import answer_with_rag, should_use_rag
from app.agent.session_store import set_current_session
from app.agent.tools import AGENT_TOOLS, estimate_commute_text
from app.city_detection import detect_city_from_text
from app.config import settings
from app.data.mongo_store import save_message
from app.data.poi_loader import load_wuhan_pois
from app.pipeline import run_lvdaner_pipeline, run_replan_pipeline

PLAN_KEYWORDS = ("规划", "路线", "行程", "一日游", "攻略", "安排", "路书")
POI_KEYWORDS = ("景点", "去哪里", "玩什么", "推荐一下", "有哪些")
REPLAN_KEYWORDS = ("换成", "改成", "改为", "不要", "去掉", "删除", "加上", "添加", "不去")
COMMUTE_ORIGIN_KEYWORDS = ("武汉东站", "武汉站", "汉口站", "武昌站", "天河机场")
COMMUTE_TIME_KEYWORDS = ("多久", "多长时间", "需要多久", "怎么过去", "怎么去")

GRAPH_MEMORY = MemorySaver()
GROUNDING_KEYWORDS = (
    "多久",
    "多长时间",
    "多少钱",
    "门票",
    "票价",
    "学生票",
    "开放时间",
    "几点开门",
    "怎么过去",
    "怎么去",
    "路线",
    "景点",
    "适合拍照",
)
FAST_CHAT_KEYWORDS = (
    "推荐",
    "想去",
    "适合",
    "怎么玩",
    "有什么",
    "吃什么",
    "住哪里",
)

# 跨城交通 / 酒店 / 门票 关键词路由
TRANSPORT_KEYWORDS = (
    "机票", "飞机", "航班", "火车票", "高铁", "动车",
    "硬座", "硬卧", "火车", "坐飞机", "坐火车", "飞", "坐高铁",
)
HOTEL_KEYWORDS = ("住", "酒店", "青旅", "民宿", "住宿", "过夜", "订房")
TICKET_KEYWORDS = ("门票", "票价", "学生票", "优惠票", "折扣票")
BOOKING_KEYWORDS = ("预订", "推荐最划算", "一键推荐", "帮我订", "怎么去最省钱", "性价比推荐")


def _has_two_cities(text: str) -> bool:
    """Detect if text mentions two distinct cities (cross-city travel intent)."""
    from app.data.poi_loader import SUPPORTED_CITY_ALIASES

    found: set[str] = set()
    for alias, canonical in SUPPORTED_CITY_ALIASES.items():
        if alias in text:
            found.add(canonical)
    return len(found) >= 2


def _has_travel_verb(text: str) -> bool:
    """Detect if text contains travel-related action verbs."""
    return any(k in text for k in ("去", "到", "飞", "往", "出发", "旅游", "旅行", "玩"))


@dataclass
class AgentReply:
    text: str
    session_id: str
    roadbook_image: str | None = None
    map_html_path: str | None = None
    tool_used: list[str] = field(default_factory=list)
    is_greeting: bool = False
    memory: dict[str, object] = field(default_factory=dict)


class LvdanerAgent:
    """Chat-first travel agent with multi-turn memory."""

    def __init__(self, session_id: str | None = None):
        self.session_id = session_id or str(uuid.uuid4())
        self._memory = GRAPH_MEMORY
        self._graph = None
        self._multi_graph = None
        self._has_llm = bool(settings.openai_api_key)
        if self._has_llm:
            self._graph = self._build_graph()
            self._multi_graph = self._build_multi_graph()

    def _build_graph(self):
        llm = ChatOpenAI(
            model=settings.model_name,
            api_key=settings.openai_api_key,
            base_url=settings.openai_api_base,
            temperature=0.2,
        )
        return create_react_agent(
            llm,
            AGENT_TOOLS,
            prompt=LVDANER_SYSTEM,
            checkpointer=self._memory,
        )

    def _build_multi_graph(self):
        """Build the multi-agent supervisor+specialist graph (lazy, cached)."""
        from app.agents.supervisor import get_multi_agent_graph

        return get_multi_agent_graph()

    def _build_fast_llm(self):
        return ChatOpenAI(
            model=settings.model_name,
            api_key=settings.openai_api_key,
            base_url=settings.openai_api_base,
            temperature=0.2,
        )

    def greet(self) -> AgentReply:
        state = load_conversation(self.session_id)
        return AgentReply(
            text=opening_message(self._has_llm),
            session_id=self.session_id,
            is_greeting=True,
            memory=state.as_public_dict(),
        )

    def chat(self, message: str) -> AgentReply:
        message = message.strip()
        state = load_conversation(self.session_id)
        interaction_id = str(uuid.uuid4())
        if not message:
            return AgentReply(
                text="说具体点也行，比如预算多少、想去哪个城市、想出片还是想吃好点，我会帮你记住。",
                session_id=self.session_id,
                memory=state.as_public_dict(),
            )

        set_current_session(self.session_id)
        self._log_user_message(message, interaction_id=interaction_id, state=state)
        detected_city = detect_city_from_text(message)
        if detected_city:
            state.city = detected_city
        state.update_from_text(message)

        if is_packing_request(message):
            save_conversation(self.session_id, state)
            reply = AgentReply(
                text=self._build_packing_reply(message, state),
                session_id=self.session_id,
                tool_used=["generate_packing_list"],
                memory=state.as_public_dict(),
            )
            self._log_assistant_reply(reply, interaction_id=interaction_id, reply_kind="packing")
            return reply

        if self._is_commute_question(message):
            save_conversation(self.session_id, state)
            reply = AgentReply(
                text=estimate_commute_text(message),
                session_id=self.session_id,
                tool_used=["estimate_commute"],
                memory=state.as_public_dict(),
            )
            self._log_assistant_reply(reply, interaction_id=interaction_id, reply_kind="commute")
            return reply

        rag_reply = self._try_rag_answer(message, state)
        if rag_reply is not None:
            save_conversation(self.session_id, state)
            self._log_assistant_reply(rag_reply, interaction_id=interaction_id, reply_kind="chat")
            return rag_reply

        should_direct_plan = self._should_direct_plan(message, state)
        if should_direct_plan:
            state.ready_to_plan = True

        save_conversation(self.session_id, state)

        if needs_followup(state, message):
            reply = AgentReply(
                text=build_followup_prompt(state),
                session_id=self.session_id,
                memory=state.as_public_dict(),
            )
            self._log_assistant_reply(reply, interaction_id=interaction_id, reply_kind="chat")
            return reply

        if self._should_use_fast_chat(message, state):
            reply = self._chat_fast(message, state)
            self._log_assistant_reply(reply, interaction_id=interaction_id, reply_kind="chat")
            return reply

        if self._graph:
            reply = self._chat_with_llm(message, state)
        else:
            reply = self._chat_offline(message, state)
        self._log_assistant_reply(reply, interaction_id=interaction_id, reply_kind=self._infer_reply_kind(reply))
        return reply

    def _is_booking_query(self, message: str) -> bool:
        """Check if the message is asking about flights, trains, hotels, or tickets."""
        return (
            any(keyword in message for keyword in TRANSPORT_KEYWORDS)
            or any(keyword in message for keyword in HOTEL_KEYWORDS)
            or any(keyword in message for keyword in TICKET_KEYWORDS)
            or any(keyword in message for keyword in BOOKING_KEYWORDS)
        )

    @staticmethod
    def _is_transport_query(message: str) -> bool:
        return any(keyword in message for keyword in TRANSPORT_KEYWORDS)

    @staticmethod
    def _is_hotel_query(message: str) -> bool:
        return any(keyword in message for keyword in HOTEL_KEYWORDS)

    @staticmethod
    def _is_ticket_query(message: str) -> bool:
        return any(keyword in message for keyword in TICKET_KEYWORDS)

    def _count_domain_hits(self, message: str) -> int:
        """Count how many specialist domains the message touches.
        2+ domains → multi-agent is more suitable.
        """
        domains = 0
        # Route: explicit plan + POI keywords
        if any(k in message for k in PLAN_KEYWORDS) or any(k in message for k in POI_KEYWORDS):
            domains += 1

        # Transport
        if self._is_transport_query(message):
            domains += 1
        # Hotel
        if self._is_hotel_query(message):
            domains += 1
        # Tickets
        if self._is_ticket_query(message):
            domains += 1

        # Cross-city travel implies multi-domain intent only when NOT a pure transport query
        # "北京去武汉玩" → multi; "北京到武汉机票" → single (just transport)
        if _has_two_cities(message) and _has_travel_verb(message):
            is_pure_transport = self._is_transport_query(message) and not (
                any(k in message for k in PLAN_KEYWORDS)
                or self._is_hotel_query(message)
                or self._is_ticket_query(message)
            )
            if domains >= 1 and not is_pure_transport:
                domains += 1  # Amplify: two cities + another domain → multi
            elif domains == 0 and not is_pure_transport:
                domains = 2  # Two cities + travel verb → route + transport

        # Booking/"一键推荐" — implies multi-domain intent
        if any(k in message for k in BOOKING_KEYWORDS):
            domains = max(domains, 2)

        return domains

    def _should_use_multi_agent(self, message: str, state: ConversationState) -> bool:
        """Use multi-agent when the message spans 2+ specialist domains."""
        if not self._has_llm or not self._multi_graph:
            return False
        # Pure chat / greeting — never multi-agent
        if len(message) <= 5:
            return False
        if is_packing_request(message):
            return False
        # Count domains
        hits = self._count_domain_hits(message)
        return hits >= 2

    def _chat_with_multi_agent(self, message: str, state: ConversationState) -> AgentReply:
        """Route through the multi-agent pipeline."""
        from app.agents.supervisor import run_multi_agent

        conv_state = state.as_public_dict()
        result = run_multi_agent(message, conversation_state=conv_state)

        reply_text = result.get("reply", "")
        tasks_used = result.get("tasks_used", [])

        # Extract roadbook assets from specialist results
        image_path = None
        map_path = None
        route = result.get("route_result", {}) or {}
        for tr in (route.get("tool_results") or []):
            inner = tr.get("result", {}) or {}
            if isinstance(inner, dict):
                image_path = image_path or inner.get("image_path")
                map_path = map_path or inner.get("map_html_path")

        # Extract tool names used
        tool_used: list[str] = []
        for key, label in [("route_result", "route"), ("transport_result", "transport"),
                           ("hotel_result", "hotel"), ("ticket_result", "ticket")]:
            r = result.get(key) or {}
            if r.get("tool_calls"):
                tool_used.extend(r["tool_calls"])

        return AgentReply(
            text=reply_text or "这个我暂时没算出来，换个说法试试？",
            session_id=self.session_id,
            roadbook_image=image_path,
            map_html_path=map_path,
            tool_used=tool_used or [f"multi_agent:{','.join(tasks_used)}"],
            memory=state.as_public_dict(),
        )

    def _should_use_fast_chat(self, message: str, state: ConversationState) -> bool:
        if not self._has_llm:
            return False
        if wants_plan(message):
            return False
        if state.ready_to_plan and state.is_ready():
            return False
        if any(keyword in message for keyword in REPLAN_KEYWORDS):
            return False
        if any(keyword in message for keyword in POI_KEYWORDS):
            return False
        if should_use_rag(message):
            return False
        if self._is_booking_query(message):
            return False  # booking queries must go through the LLM graph
        return any(keyword in message for keyword in FAST_CHAT_KEYWORDS) or len(message) <= 18

    def _chat_fast(self, message: str, state: ConversationState) -> AgentReply:
        llm = self._build_fast_llm()
        contextual_message = self._build_contextual_message(message, state)
        resp = llm.invoke([HumanMessage(content=contextual_message)])
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        return AgentReply(
            text=text,
            session_id=self.session_id,
            memory=state.as_public_dict(),
        )

    def _chat_with_llm(self, message: str, state: ConversationState) -> AgentReply:
        # Multi-agent path: user spans 2+ specialist domains
        if self._should_use_multi_agent(message, state):
            return self._chat_with_multi_agent(message, state)

        # If user asks for both planning AND booking, don't force plan-only prompt —
        # let the LLM handle both tools naturally.
        has_booking = self._is_booking_query(message)
        if state.ready_to_plan and state.is_ready() and not wants_plan(message):
            if has_booking:
                enriched_message = self._build_contextual_message(message, state)
            else:
                enriched_message = self._build_planning_message(message, state)
        elif state.ready_to_plan and state.is_ready():
            if has_booking:
                enriched_message = self._build_contextual_message(message, state)
            else:
                enriched_message = self._build_planning_message(message, state)
        else:
            enriched_message = self._build_contextual_message(message, state)

        config = {"configurable": {"thread_id": self.session_id}}
        result = self._graph.invoke(
            {"messages": [HumanMessage(content=enriched_message)]},
            config=config,
        )
        messages: list[BaseMessage] = result.get("messages", [])
        text = self._last_ai_text(messages)
        tools_used = self._extract_tool_names(messages)
        image_path, map_path = self._extract_assets(messages)
        grounded_text = grounded_reply_from_messages(messages)

        if grounded_text:
            text = grounded_text
        elif tools_used and len(text) < 30:
            text = self._fallback_summary(messages) or text
        elif self._needs_grounding(message):
            text = self._grounding_fallback(message, state, text)

        if not tools_used and state.is_ready() and not state.ready_to_plan and not wants_plan(message):
            text = (
                f"{text}\n\n我已经记住了：{state.to_context_note()}。"
                "如果你不再补人数或天数，我会默认按 1 人 1 日来继续规划。"
                "你下一句直接说“帮我规划”就能接着出路线。"
            )

        return AgentReply(
            text=text,
            session_id=self.session_id,
            roadbook_image=image_path,
            map_html_path=map_path,
            tool_used=tools_used,
            memory=state.as_public_dict(),
        )

    def _chat_offline(self, message: str, state: ConversationState) -> AgentReply:
        if is_packing_request(message):
            return AgentReply(
                text=self._build_packing_reply(message, state),
                session_id=self.session_id,
                tool_used=["generate_packing_list"],
                memory=state.as_public_dict(),
            )

        if self._is_booking_query(message):
            return AgentReply(
                text=(
                    "比价推荐功能需要大模型来驱动，目前是离线模式。\n"
                    "配置 OPENAI_API_KEY 后就能帮你搜机票、火车票、酒店和门票了！\n"
                    "配置方式：在 .env 文件里填上 OPENAI_API_KEY=sk-xxx"
                ),
                session_id=self.session_id,
                memory=state.as_public_dict(),
            )

        if any(keyword in message for keyword in REPLAN_KEYWORDS):
            try:
                result = run_replan_pipeline(message, generate_image=True, session_id=self.session_id)
                return self._wrap_roadbook(result, "replan_roadbook", "改好了，你先看这版顺不顺。", state)
            except ValueError as error:
                return AgentReply(text=str(error), session_id=self.session_id, memory=state.as_public_dict())

        should_plan = self._should_direct_plan(message, state)
        if should_plan and state.is_ready():
            query = state.to_plan_query()
            try:
                result = run_lvdaner_pipeline(query, generate_image=True, session_id=self.session_id)
            except ValueError as error:
                return AgentReply(text=str(error), session_id=self.session_id, memory=state.as_public_dict())
            state.ready_to_plan = True
            save_conversation(self.session_id, state)
            return self._wrap_roadbook(result, "plan_roadbook", result.lvdaner_comment, state)

        if any(keyword in message for keyword in POI_KEYWORDS):
            pois = load_wuhan_pois()
            names = [
                f"{poi.name}（{'免费' if poi.student_ticket == 0 else f'学生票 {poi.student_ticket} 元'}）"
                for poi in pois[:8]
            ]
            return AgentReply(
                text=(
                    f"我这边有 {len(pois)} 个武汉核心点位，比如：\n"
                    + "、".join(names)
                    + "。\n你更想看哪一类，或者直接告诉我预算和偏好，我帮你串成一条路线。"
                ),
                session_id=self.session_id,
                memory=state.as_public_dict(),
            )

        reply, trigger = offline_reply(state, message)
        save_conversation(self.session_id, state)
        if trigger and state.is_ready():
            try:
                result = run_lvdaner_pipeline(
                    state.to_plan_query(), generate_image=True, session_id=self.session_id
                )
            except ValueError as error:
                return AgentReply(text=str(error), session_id=self.session_id, memory=state.as_public_dict())
            return self._wrap_roadbook(result, "plan_roadbook", reply, state)

        return AgentReply(text=reply, session_id=self.session_id, memory=state.as_public_dict())

    def _wrap_roadbook(self, result, tool: str, intro: str, state: ConversationState) -> AgentReply:
        highlights = []
        for stop in result.plan.stops[:4]:
            highlights.append(f"- {stop.poi.name}（{stop.arrive_time}，{stop.transport_mode}到达）")
        if len(result.plan.stops) > 4:
            highlights.append(f"- 还有 {len(result.plan.stops) - 4} 站")

        lines = [
            intro,
            "",
            f"一共 {len(result.plan.stops)} 站，预计花费 {result.plan.total_cost} 元（含交通 {result.plan.transport_cost_total} 元）。",
            "",
            "几个亮点：",
            *highlights,
            "",
            "详细路线、地图和长图都已经生成好了。要换点、删点、加点，直接告诉我。",
        ]
        if result.validation and result.validation.issues:
            lines.append(f"\n小提醒：{result.validation.issues[0].lvdaner_quip}")

        return AgentReply(
            text="\n".join(lines),
            session_id=self.session_id,
            roadbook_image=result.image_path,
            map_html_path=result.map_html_path,
            tool_used=[tool],
            memory=state.as_public_dict(),
        )

    def _try_rag_answer(self, message: str, state: ConversationState) -> AgentReply | None:
        if not should_use_rag(message):
            return None
        text = answer_with_rag(message, city_name=state.city, limit=3)
        if not text:
            return AgentReply(
                text="这类信息我优先查本地知识库，但这次没检索到足够可靠的内容。你可以把问题说得更具体一点，比如直接带上景点名。",
                session_id=self.session_id,
                tool_used=["search_city_knowledge"],
                memory=state.as_public_dict(),
            )
        return AgentReply(
            text=text,
            session_id=self.session_id,
            tool_used=["search_city_knowledge"],
            memory=state.as_public_dict(),
        )

    def _should_direct_plan(self, message: str, state: ConversationState) -> bool:
        if not state.is_ready():
            return False
        if wants_plan(message):
            return True
        return confirms_plan(message) and state.turn_count >= 2

    @staticmethod
    def _needs_grounding(message: str) -> bool:
        return any(keyword in message for keyword in GROUNDING_KEYWORDS)

    def _grounding_fallback(self, message: str, state: ConversationState, current_text: str) -> str:
        lowered = message.strip()

        if any(origin in lowered for origin in COMMUTE_ORIGIN_KEYWORDS):
            return "这类通勤时间我不乱猜。你直接说清楚目的地，比如“从武汉东站到黄鹤楼多久”，或者先让我给你生成路线。"

        poi = self._match_poi_from_text(message)
        if poi and any(keyword in lowered for keyword in ("门票", "学生票", "适合拍照", "景点")):
            grounded = build_grounded_reply(poi.model_dump())
            if grounded:
                return grounded

        if any(keyword in lowered for keyword in ("路线", "规划", "行程")) and not state.is_ready():
            return "我先不瞎排路线。你至少告诉我预算、城市和偏好里的两项，比如“100元、武汉、想出片和美食”。"

        return current_text or "这题我现在没有拿到可靠依据，所以先不乱猜。你可以再补一句更具体的条件。"

    @staticmethod
    def _match_poi_from_text(message: str):
        for poi in load_wuhan_pois():
            if poi.name in message or message in poi.name:
                return poi
        return None

    @staticmethod
    def _is_commute_question(message: str) -> bool:
        return any(origin in message for origin in COMMUTE_ORIGIN_KEYWORDS) and any(
            keyword in message for keyword in COMMUTE_TIME_KEYWORDS
        )

    @staticmethod
    def _build_contextual_message(message: str, state: ConversationState) -> str:
        context_note = state.to_context_note()
        if not context_note:
            return message
        return (
            f"【你已经确认的用户信息】{context_note}\n"
            f"【用户这一轮最新输入】{message}\n"
            "如果信息还不够就继续追问；如果已经足够，可以提醒用户直接让我开始规划。"
        )

    @staticmethod
    def _build_planning_message(message: str, state: ConversationState) -> str:
        return (
            f"【你已经确认的用户信息】{state.to_context_note()}\n"
            f"【用户这一轮最新输入】{message}\n"
            f"【请直接按这个需求开始规划】{state.to_plan_query()}\n"
            "如果用户是在确认开始规划，请直接调用规划工具，不要重复追问预算和偏好。"
        )

    @staticmethod
    def _last_ai_text(messages: list[BaseMessage]) -> str:
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content and not getattr(msg, "tool_calls", None):
                return msg.content if isinstance(msg.content, str) else str(msg.content)
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content:
                return msg.content if isinstance(msg.content, str) else str(msg.content)
        return "我这边刚刚卡了一下，你再说一遍试试。"

    @staticmethod
    def _fallback_summary(messages: list[BaseMessage]) -> str | None:
        for msg in reversed(messages):
            if isinstance(msg, ToolMessage):
                try:
                    data = json.loads(msg.content)
                    if data.get("comment"):
                        parts = [data["comment"]]
                        if data.get("total_cost"):
                            parts.append(f"预计总花费 {data['total_cost']} 元，路线已经生成。")
                        return "\n".join(parts)
                except (json.JSONDecodeError, TypeError):
                    pass
        return None

    @staticmethod
    def _extract_tool_names(messages: list[BaseMessage]) -> list[str]:
        names: list[str] = []
        for msg in messages:
            if isinstance(msg, AIMessage):
                for call in getattr(msg, "tool_calls", None) or []:
                    if name := call.get("name"):
                        names.append(name)
        return names

    @staticmethod
    def _extract_assets(messages: list[BaseMessage]) -> tuple[str | None, str | None]:
        image_path = map_path = None
        for msg in reversed(messages):
            if isinstance(msg, ToolMessage):
                try:
                    data = json.loads(msg.content)
                    if isinstance(data, dict):
                        image_path = image_path or data.get("image_path")
                        map_path = map_path or data.get("map_html_path")
                except (json.JSONDecodeError, TypeError):
                    content = str(msg.content)
                    if not image_path:
                        match = re.search(r'"image_path"\s*:\s*"([^"]+)"', content)
                        if match:
                            image_path = match.group(1)
                    if not map_path:
                        match = re.search(r'"map_html_path"\s*:\s*"([^"]+)"', content)
                        if match:
                            map_path = match.group(1)
        return image_path, map_path

    @staticmethod
    def _infer_reply_kind(reply: AgentReply) -> str:
        if "generate_packing_list" in reply.tool_used:
            return "packing"
        if "estimate_commute" in reply.tool_used:
            return "commute"
        if any(name in reply.tool_used for name in ("plan_roadbook", "replan_roadbook")):
            return "plan"
        if reply.is_greeting:
            return "greeting"
        return "chat"

    def _log_user_message(self, message: str, *, interaction_id: str, state: ConversationState) -> None:
        save_message(
            self.session_id,
            "user",
            message,
            interaction_id=interaction_id,
            metadata={"memory_before": state.as_public_dict()},
        )

    def _log_assistant_reply(self, reply: AgentReply, *, interaction_id: str, reply_kind: str) -> None:
        save_message(
            self.session_id,
            "assistant",
            reply.text,
            interaction_id=interaction_id,
            reply_kind=reply_kind,
            tools_used=reply.tool_used,
            metadata={
                "memory_after": reply.memory,
                "roadbook_image": reply.roadbook_image,
                "map_html_path": reply.map_html_path,
            },
        )

    @staticmethod
    def _build_packing_reply(message: str, state: ConversationState) -> str:
        items = ["身份证/学生证", "手机", "充电器", "充电宝", "纸巾/湿巾", "少量常备药"]

        if state.days and state.days >= 2:
            items.extend(["换洗衣物", "睡衣", "洗漱用品旅行装"])
        else:
            items.append("轻便随身包")

        if any(keyword in message for keyword in ("夏", "热", "高温", "30 度", "海边")):
            items.extend(["防晒霜", "遮阳帽", "墨镜"])
        if any(keyword in message for keyword in ("雨", "多雨", "下雨")):
            items.extend(["折叠伞", "防水袋", "速干备用袜"])
        if any(keyword in message for keyword in ("拍照", "出片", "女生")):
            items.extend(["补妆用品", "小镜子", "便携梳子", "更出片的一套备用穿搭"])
        if any(keyword in message for keyword in ("相机", "摄影")):
            items.extend(["相机/镜头", "备用电池", "存储卡"])
        if any(keyword in message for keyword in ("轻装", "极简")):
            items = [item for item in items if item not in {"换洗衣物", "睡衣"}]

        deduped = []
        seen = set()
        for item in items:
            if item not in seen:
                seen.add(item)
                deduped.append(item)

        intro = "这次我先按你的出行场景整理一版行李清单，不按路线来排。"
        if state.days:
            intro += f" 目前按 {state.days} 天来考虑。"
        if state.interests:
            intro += f" 你提到的偏好里，我重点照顾了 {'、'.join(state.interests)}。"

        lines = [intro, "", "建议优先带这些："]
        lines.extend(f"- {item}" for item in deduped[:12])
        lines.append("")
        lines.append("如果你愿意，我下一步还可以继续帮你细化成：证件类 / 穿搭类 / 洗漱类 / 电子设备类 四栏清单。")
        return "\n".join(lines)


def create_agent(session_id: str | None = None) -> LvdanerAgent:
    return LvdanerAgent(session_id=session_id)
