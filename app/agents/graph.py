"""[DEPRECATED] 旧版线性多 Agent 编排：意图理解 → 偏好提取 → 行程规划 → 结果汇总。

已由 supervisor.py + specialists.py + synthesizer.py 替代。
新架构使用 Supervisor + 并行 Specialist 模式，保留此文件仅供参考。
"""

from __future__ import annotations

import json
import operator
import uuid
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode

from app.config import settings
from app.schemas import TravelRecommendation, UserPreference
from app.tools.travel_tools import ALL_TOOLS, LOCAL_FOOD, MOCK_ATTRACTIONS, MOCK_WEATHER

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]
    user_query: str
    preference: dict | None
    recommendation: dict | None
    agent_trace: Annotated[list[str], operator.add]
    next_agent: str


# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------


def get_llm():
    return ChatOpenAI(
        model=settings.model_name,
        api_key=settings.openai_api_key or "sk-placeholder",
        base_url=settings.openai_api_base,
        temperature=0.3,
    )


# ---------------------------------------------------------------------------
# Agent nodes
# ---------------------------------------------------------------------------

INTENT_SYSTEM = """你是旅游推荐系统的意图分析 Agent。
判断用户是否在请求旅行规划/推荐。输出 JSON：
{"intent": "travel_plan" | "chat", "summary": "一句话概括用户需求"}
只输出 JSON，不要其他文字。"""

PREFERENCE_SYSTEM = """你是偏好提取 Agent。从用户描述中提取结构化偏好，输出 JSON：
{
  "destination": "城市名",
  "days": 3,
  "budget": "经济|中等|高端",
  "interests": ["标签1", "标签2"],
  "travel_style": "休闲|深度|打卡",
  "start_date": null,
  "group": "独自|情侣|家庭|朋友",
  "extra_notes": ""
}
缺失字段用合理默认值。只输出 JSON。"""

PLANNER_SYSTEM = """你是行程规划 Agent。根据用户偏好和工具返回的数据，生成完整旅行推荐。
你必须调用工具获取景点、天气、预算、美食信息，再综合规划。
最终用中文给出清晰、可执行的推荐。"""

CRITIC_SYSTEM = """你是质量审核 Agent。检查行程是否合理：
- 每天景点数量是否适中（2-4个）
- 是否符合用户兴趣和预算
- 有无明显路线冲突
如有问题简要指出并给出修改建议；若合理则输出「审核通过」及简短亮点。"""


def intent_agent(state: AgentState) -> dict:
    llm = get_llm()
    resp = llm.invoke(
        [
            SystemMessage(content=INTENT_SYSTEM),
            HumanMessage(content=state["user_query"]),
        ]
    )
    content = resp.content if isinstance(resp.content, str) else str(resp.content)
    try:
        data = json.loads(content.strip().strip("`").replace("json", "").strip())
        intent = data.get("intent", "travel_plan")
    except json.JSONDecodeError:
        intent = "travel_plan"

    next_agent = "preference" if intent == "travel_plan" else "chat"
    return {
        "agent_trace": [f"[意图分析] → {next_agent}"],
        "next_agent": next_agent,
        "messages": [AIMessage(content=content)],
    }


def preference_agent(state: AgentState) -> dict:
    llm = get_llm()
    resp = llm.invoke(
        [
            SystemMessage(content=PREFERENCE_SYSTEM),
            HumanMessage(content=state["user_query"]),
        ]
    )
    content = resp.content if isinstance(resp.content, str) else str(resp.content)
    try:
        raw = content.strip().strip("`").replace("json", "").strip()
        pref = json.loads(raw)
        UserPreference(**pref)  # validate
    except (json.JSONDecodeError, Exception):
        pref = {
            "destination": "成都",
            "days": 3,
            "budget": "中等",
            "interests": ["美食", "自然"],
            "travel_style": "休闲",
            "group": "情侣",
            "extra_notes": state["user_query"],
        }

    return {
        "preference": pref,
        "agent_trace": [f"[偏好提取] 目的地={pref.get('destination')}, {pref.get('days')}天"],
        "next_agent": "planner",
        "messages": [AIMessage(content=json.dumps(pref, ensure_ascii=False))],
    }


def planner_agent(state: AgentState) -> dict:
    llm = get_llm().bind_tools(ALL_TOOLS)
    pref = state.get("preference") or {}
    pref_text = json.dumps(pref, ensure_ascii=False)

    messages = [
        SystemMessage(content=PLANNER_SYSTEM),
        HumanMessage(
            content=f"用户偏好：\n{pref_text}\n\n原始需求：{state['user_query']}\n\n请先调用工具收集信息，再规划行程。"
        ),
    ]

    resp = llm.invoke(messages)
    tool_calls = getattr(resp, "tool_calls", None) or []

    if tool_calls:
        return {
            "agent_trace": [f"[行程规划] 调用工具 {len(tool_calls)} 次"],
            "messages": [resp],
            "next_agent": "tools",
        }

    return {
        "agent_trace": ["[行程规划] 生成最终方案"],
        "messages": [resp],
        "next_agent": "critic",
    }


def critic_agent(state: AgentState) -> dict:
    llm = get_llm()
    last = state["messages"][-1].content if state["messages"] else ""
    pref = json.dumps(state.get("preference") or {}, ensure_ascii=False)

    resp = llm.invoke(
        [
            SystemMessage(content=CRITIC_SYSTEM),
            HumanMessage(content=f"偏好：{pref}\n\n方案：{last}"),
        ]
    )
    content = resp.content if isinstance(resp.content, str) else str(resp.content)

    recommendation = _build_recommendation(state, content)

    return {
        "agent_trace": ["[质量审核] 完成"],
        "recommendation": recommendation,
        "next_agent": "end",
        "messages": [resp],
    }


def chat_agent(state: AgentState) -> dict:
    llm = get_llm()
    resp = llm.invoke(
        [
            SystemMessage(
                content="你是友好的旅游助手。用户未在请求具体行程规划时，介绍你能做的旅行推荐能力，并引导用户提供目的地、天数、预算、兴趣。"
            ),
            HumanMessage(content=state["user_query"]),
        ]
    )
    return {
        "agent_trace": ["[闲聊] 引导用户补充需求"],
        "next_agent": "end",
        "messages": [resp],
    }


def after_tools(state: AgentState) -> dict:
    """工具执行后继续规划。"""
    llm = get_llm()
    pref = json.dumps(state.get("preference") or {}, ensure_ascii=False)
    resp = llm.invoke(
        [
            SystemMessage(content=PLANNER_SYSTEM + "\n\n工具结果已在上下文中，请输出完整中文行程推荐。"),
            *state["messages"],
            HumanMessage(content=f"请基于以上工具结果和用户偏好 {pref} 输出完整行程。"),
        ]
    )
    return {
        "agent_trace": ["[行程规划] 基于工具结果生成方案"],
        "messages": [resp],
        "next_agent": "critic",
    }


def _build_recommendation(state: AgentState, critic_note: str) -> dict:
    pref = state.get("preference") or {}
    dest = pref.get("destination", "未知")
    days = pref.get("days", 3)
    last_msg = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, AIMessage) and msg.content:
            last_msg = msg.content if isinstance(msg.content, str) else str(msg.content)
            break

    attractions = MOCK_ATTRACTIONS.get(dest.replace("市", ""), [])[:5]
    itinerary = []
    for d in range(1, days + 1):
        day_attr = [a["name"] for a in attractions[(d - 1) * 2 : d * 2]]
        itinerary.append(
            {
                "day": d,
                "theme": f"第{d}天",
                "attractions": day_attr or [f"{dest}市区游览"],
                "meals": ["当地特色午餐", "推荐餐厅晚餐"],
                "tips": "",
            }
        )

    city_key = dest.replace("市", "")
    return TravelRecommendation(
        destination=dest,
        summary=last_msg[:500] if last_msg else f"{dest}{days}日行程推荐",
        highlights=[critic_note[:200], f"适合{pref.get('travel_style', '休闲')}型旅行"],
        attractions=[{**a} for a in attractions],
        itinerary=itinerary,
        budget_estimate=f"{pref.get('budget', '中等')}档，约 {days * 600 * 2} 元/2人",
        packing_tips=[MOCK_WEATHER.get(city_key, {}).get("tips", "关注天气预报")],
        local_food=LOCAL_FOOD.get(city_key, ["当地美食"]),
    ).model_dump()


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------


def route_after_intent(state: AgentState) -> Literal["preference", "chat"]:
    return state.get("next_agent", "preference")  # type: ignore


def route_after_preference(_: AgentState) -> Literal["planner"]:
    return "planner"


def route_after_planner(state: AgentState) -> Literal["tools", "critic"]:
    n = state.get("next_agent", "critic")
    return "tools" if n == "tools" else "critic"


def route_after_tools(_: AgentState) -> Literal["planner_finalize"]:
    return "planner_finalize"


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------

tool_node = ToolNode(ALL_TOOLS)


def build_travel_graph():
    graph = StateGraph(AgentState)

    graph.add_node("intent", intent_agent)
    graph.add_node("preference", preference_agent)
    graph.add_node("planner", planner_agent)
    graph.add_node("tools", tool_node)
    graph.add_node("planner_finalize", after_tools)
    graph.add_node("critic", critic_agent)
    graph.add_node("chat", chat_agent)

    graph.set_entry_point("intent")
    graph.add_conditional_edges("intent", route_after_intent, {"preference": "preference", "chat": "chat"})
    graph.add_edge("preference", "planner")
    graph.add_conditional_edges("planner", route_after_planner, {"tools": "tools", "critic": "critic"})
    graph.add_edge("tools", "planner_finalize")
    graph.add_edge("planner_finalize", "critic")
    graph.add_edge("critic", END)
    graph.add_edge("chat", END)

    return graph.compile()


_travel_graph = None


def get_travel_graph():
    global _travel_graph
    if _travel_graph is None:
        _travel_graph = build_travel_graph()
    return _travel_graph


def run_travel_agent(user_query: str, session_id: str | None = None) -> dict:
    sid = session_id or str(uuid.uuid4())
    graph = get_travel_graph()
    result = graph.invoke(
        {
            "messages": [],
            "user_query": user_query,
            "preference": None,
            "recommendation": None,
            "agent_trace": [],
            "next_agent": "",
        }
    )

    reply = ""
    for msg in reversed(result.get("messages", [])):
        if isinstance(msg, AIMessage) and msg.content:
            reply = msg.content if isinstance(msg.content, str) else str(msg.content)
            break

    return {
        "session_id": sid,
        "reply": reply,
        "recommendation": result.get("recommendation"),
        "agent_trace": result.get("agent_trace", []),
    }
