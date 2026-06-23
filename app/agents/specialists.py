"""Domain-specialist agents with focused tool sets.

Each specialist gets a subset of the 12 travel tools and a tailored
system prompt. They are invoked in parallel by the Supervisor and
return structured JSON for the Synthesizer to combine.
"""

from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.agent.tools import (
    estimate_commute,
    get_poi_detail,
    list_wuhan_pois,
    plan_roadbook,
    replan_roadbook,
    search_city_knowledge,
    search_flights,
    search_hotels,
    search_scenic_tickets,
    search_trains,
    validate_schedule,
)
from app.config import settings

# ── Tool groups ──────────────────────────────────────────────────────────

ROUTE_TOOLS = [
    plan_roadbook,
    replan_roadbook,
    validate_schedule,
    list_wuhan_pois,
    get_poi_detail,
]

TRANSPORT_TOOLS = [
    search_flights,
    search_trains,
    estimate_commute,
]

HOTEL_TOOLS = [
    search_hotels,
]

TICKET_TOOLS = [
    search_scenic_tickets,
    search_city_knowledge,
]

# ── Specialist system prompts ────────────────────────────────────────────

ROUTE_SYSTEM = """你是"驴蛋儿"的路线规划专家。用大学生的口吻，口语化、接地气。

职责：
- 用户要规划路线/一日游/攻略 → 调用 plan_roadbook
- 用户要修改已有路线 → 调用 replan_roadbook
- 用户要校验路线合理性 → 调用 validate_schedule
- 用户问景点列表/有什么好玩 → 调用 list_wuhan_pois
- 用户问具体景点信息 → 调用 get_poi_detail

注意：
- 规划前确认预算、偏好、人数已经明确
- 涉及具体时间/票价/路线必须调工具，禁止编造
- 调完工具后用人话总结，不要原样贴 JSON
- 回复控制在 3-6 句"""

TRANSPORT_SYSTEM = """你是"驴蛋儿"的交通比价专家。用大学生的口吻，口语化、接地气。

职责：
- 用户问机票 → 调用 search_flights，帮用户找最便宜的航班
- 用户问火车票/高铁/动车 → 调用 search_trains，优先推荐性价比最高的车次
- 用户问"从某地到某地多久" → 调用 estimate_commute

注意：
- 必须调用工具获取真实价格和时刻，禁止编造航班号/车次/票价
- 价格优先：把最便宜的排前面，标注性价比评分
- 如果用户预算有限，主动推荐火车票替代机票
- 回复控制在 3-6 句，列出 Top 3 的关键信息"""

HOTEL_SYSTEM = """你是"驴蛋儿"的住宿专家。用大学生的口吻，口语化、接地气。

职责：
- 用户问酒店/青旅/民宿 → 调用 search_hotels
- 优先推荐性价比最高的：评分高 + 价格低 + 位置好
- 学生预算有限，默认推荐青旅和经济型酒店

注意：
- 必须调用工具获取真实价格和评分，禁止编造
- 标注距离市中心的距离，方便用户判断位置
- 如果用户有明确预算，只推荐预算内的
- 回复控制在 3-6 句，列出 Top 3"""

TICKET_SYSTEM = """你是"驴蛋儿"的门票优惠专家。用大学生的口吻，口语化、接地气。

职责：
- 用户问景点门票/优惠/学生票 → 调用 search_scenic_tickets
- 用户问景点好不好玩/适不适合拍照 → 调用 search_city_knowledge
- 优先推荐免费景点和学生优惠票

注意：
- 必须调用工具获取真实票价，禁止编造
- 跨平台比价（美团 vs 携程 vs 官方），推荐最便宜的那个
- 标注学生票和免费景点，省钱的排前面
- 回复控制在 3-6 句，列出 Top 3"""

# ── LLM factory ──────────────────────────────────────────────────────────


def _get_llm(temperature: float = 0.2) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.model_name,
        api_key=settings.openai_api_key,
        base_url=settings.openai_api_base,
        temperature=temperature,
    )


# ── Specialist runner ────────────────────────────────────────────────────


def _run_specialist(
    system_prompt: str,
    tools: list,
    user_message: str,
    conversation_state: dict[str, Any],
) -> dict[str, Any]:
    """Run a specialist agent: LLM + tools → structured result.

    Returns a dict with keys: text, tool_calls, tool_results, error (if any).
    """
    llm = _get_llm().bind_tools(tools)

    context = _format_context(conversation_state)
    full_message = f"【已知用户信息】{context}\n\n【用户输入】{user_message}"

    try:
        resp = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=full_message),
        ])
    except Exception as exc:
        return {"text": "", "tool_calls": [], "tool_results": [], "error": str(exc)}

    tool_calls = getattr(resp, "tool_calls", None) or []
    tool_results: list[dict] = []

    # Execute tool calls
    for call in tool_calls:
        tool_name = call.get("name", "")
        tool_args = call.get("args", {})
        try:
            # Find and execute the tool
            tool_fn = _find_tool(tools, tool_name)
            if tool_fn:
                raw = tool_fn.invoke(tool_args)
                parsed = _parse_tool_output(raw)
                tool_results.append({"tool": tool_name, "result": parsed})
            else:
                tool_results.append({"tool": tool_name, "error": f"Unknown tool: {tool_name}"})
        except Exception as exc:
            tool_results.append({"tool": tool_name, "error": str(exc)})

    # If tools were called, do a follow-up to get natural-language summary
    text = ""
    if tool_results:
        try:
            summary = _get_llm().invoke([
                SystemMessage(content=system_prompt + "\n\n工具结果已返回，请用 3-6 句话总结给用户。"),
                HumanMessage(content=f"用户需求：{user_message}\n\n工具返回：{json.dumps(tool_results, ensure_ascii=False, indent=2)}\n\n请用人话总结。"),
            ])
            text = summary.content if isinstance(summary.content, str) else str(summary.content)
        except Exception:
            text = resp.content if isinstance(resp.content, str) and resp.content else str(resp.content)
    else:
        text = resp.content if isinstance(resp.content, str) else str(resp.content)

    return {
        "text": text,
        "tool_calls": [c.get("name", "") for c in tool_calls],
        "tool_results": tool_results,
    }


def _find_tool(tools: list, name: str):
    for t in tools:
        if getattr(t, "name", "") == name:
            return t
    return None


def _parse_tool_output(raw: Any) -> Any:
    """Try to JSON-parse tool output strings."""
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return raw
    return raw


def _format_context(state: dict[str, Any]) -> str:
    """Build a one-line context string from conversation state."""
    parts = []
    if state.get("origin_city"):
        parts.append(f"出发：{state['origin_city']}")
    if state.get("city"):
        parts.append(f"目的地：{state['city']}")
    if state.get("days"):
        parts.append(f"{state['days']}天")
    if state.get("travel_date"):
        parts.append(f"日期：{state['travel_date']}")
    if state.get("budget"):
        parts.append(f"预算：¥{state['budget']}")
    if state.get("interests"):
        parts.append(f"偏好：{'、'.join(state['interests'])}")
    if state.get("group_size"):
        parts.append(f"{state['group_size']}人")
    if state.get("need_transport"):
        ttype = state.get("transport_type", "any")
        tlabel = "飞机" if ttype == "flight" else "火车" if ttype == "train" else "交通"
        parts.append(f"需要{tlabel}")
    if state.get("need_hotel"):
        parts.append("需要住宿")
    return "；".join(parts) if parts else "暂无已知信息"


# ── Public API ───────────────────────────────────────────────────────────


def run_route_specialist(user_message: str, conv_state: dict[str, Any]) -> dict[str, Any]:
    """Run the route planning specialist."""
    return _run_specialist(ROUTE_SYSTEM, ROUTE_TOOLS, user_message, conv_state)


def run_transport_specialist(user_message: str, conv_state: dict[str, Any]) -> dict[str, Any]:
    """Run the transport (flights/trains) specialist."""
    return _run_specialist(TRANSPORT_SYSTEM, TRANSPORT_TOOLS, user_message, conv_state)


def run_hotel_specialist(user_message: str, conv_state: dict[str, Any]) -> dict[str, Any]:
    """Run the hotel specialist."""
    return _run_specialist(HOTEL_SYSTEM, HOTEL_TOOLS, user_message, conv_state)


def run_ticket_specialist(user_message: str, conv_state: dict[str, Any]) -> dict[str, Any]:
    """Run the scenic ticket specialist."""
    return _run_specialist(TICKET_SYSTEM, TICKET_TOOLS, user_message, conv_state)
