"""Supervisor + parallel specialist dispatch + StateGraph orchestration.

Architecture:
  User message → Supervisor LLM (decides which specialists to invoke)
    → Parallel specialists (ThreadPoolExecutor, up to 4 concurrent)
    → Synthesizer (merges results into one reply)

The graph uses LangGraph StateGraph with a single "execute" node
that handles the full flow internally, keeping the state machine simple.
"""

from __future__ import annotations

import json
import operator
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from app.agents.specialists import (
    run_hotel_specialist,
    run_route_specialist,
    run_ticket_specialist,
    run_transport_specialist,
)
from app.agents.synthesizer import synthesize
from app.config import settings

# ── Supervisor system prompt ─────────────────────────────────────────────

SUPERVISOR_SYSTEM = """你是"驴蛋儿"的任务调度器。分析用户输入，决定需要调用哪些专家。

专家列表：
- route: 路线规划（含景点查询、行程安排、路线修改）
- transport: 机票/火车票/通勤时间查询
- hotel: 酒店/青旅/民宿搜索
- ticket: 景点门票优惠比价

规则：
1. 用户说"帮我规划/一日游/路线/攻略" → route
2. 用户说"机票/飞机/航班/火车票/高铁/动车/怎么过去/多久" → transport
3. 用户说"住/酒店/青旅/民宿/过夜/住宿" → hotel
4. 用户说"门票/票价/学生票/优惠/折扣/免费景点" → ticket
5. 聊天/问候/闲聊 → 不需要任何专家
6. 同时命中多个领域 → 列出所有匹配的

输出纯 JSON，不要 markdown：
{"tasks": ["route", "transport"], "summary": "一句话概括用户需求"}"""

# ── State ─────────────────────────────────────────────────────────────────


class MultiAgentState(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]
    user_query: str
    conversation_state: dict[str, Any]
    specialist_tasks: list[str]
    route_result: dict[str, Any] | None
    transport_result: dict[str, Any] | None
    hotel_result: dict[str, Any] | None
    ticket_result: dict[str, Any] | None
    final_reply: str


# ── Supervisor node ──────────────────────────────────────────────────────


def _get_llm(temperature: float = 0.1) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.model_name,
        api_key=settings.openai_api_key,
        base_url=settings.openai_api_base,
        temperature=temperature,
    )


def _parse_supervisor_output(raw: str) -> dict[str, Any]:
    """Parse supervisor JSON output, with graceful fallback."""
    text = raw.strip()
    # Strip markdown code fences
    for prefix in ("```json", "```"):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
    if text.endswith("```"):
        text = text[:-3].strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Fallback: keyword-based task detection
        return _fallback_task_detect(text)


def _fallback_task_detect(text: str) -> dict[str, Any]:
    """Simple keyword matching when LLM JSON parse fails."""
    tasks = []
    route_kw = ("规划", "路线", "一日游", "攻略", "行程", "路书", "景点", "玩什么")
    transport_kw = ("机票", "飞机", "航班", "火车票", "高铁", "动车", "硬座", "火车", "多久", "怎么过去")
    hotel_kw = ("住", "酒店", "青旅", "民宿", "住宿", "过夜")
    ticket_kw = ("门票", "票价", "学生票", "优惠票")

    if any(k in text for k in route_kw):
        tasks.append("route")
    if any(k in text for k in transport_kw):
        tasks.append("transport")
    if any(k in text for k in hotel_kw):
        tasks.append("hotel")
    if any(k in text for k in ticket_kw):
        tasks.append("ticket")

    return {"tasks": tasks, "summary": text[:80]}


def supervisor_node(state: MultiAgentState) -> dict[str, Any]:
    """Parse user intent, dispatch specialists in parallel, synthesize reply."""
    user_query = state["user_query"]
    conv_state = state.get("conversation_state", {})

    # 1. Decide which specialists to invoke
    llm = _get_llm()
    try:
        resp = llm.invoke([
            SystemMessage(content=SUPERVISOR_SYSTEM),
            HumanMessage(content=user_query),
        ])
        raw = resp.content if isinstance(resp.content, str) else str(resp.content)
        decision = _parse_supervisor_output(raw)
    except Exception:
        decision = _fallback_task_detect(user_query)

    tasks: list[str] = decision.get("tasks", [])
    summary = decision.get("summary", user_query[:60])

    if not tasks:
        return {
            "specialist_tasks": [],
            "final_reply": "",
            "messages": [],
        }

    # 2. Execute specialists in parallel
    specialist_map = {
        "route": ("route_result", run_route_specialist),
        "transport": ("transport_result", run_transport_specialist),
        "hotel": ("hotel_result", run_hotel_specialist),
        "ticket": ("ticket_result", run_ticket_specialist),
    }

    results: dict[str, Any] = {
        "specialist_tasks": tasks,
        "route_result": None,
        "transport_result": None,
        "hotel_result": None,
        "ticket_result": None,
    }

    with ThreadPoolExecutor(max_workers=min(4, len(tasks))) as executor:
        futures = {}
        for task in tasks:
            if task in specialist_map:
                key, fn = specialist_map[task]
                futures[executor.submit(fn, user_query, conv_state)] = key

        for future in as_completed(futures, timeout=45):
            key = futures[future]
            try:
                results[key] = future.result()
            except Exception as exc:
                results[key] = {"text": "", "tool_calls": [], "tool_results": [], "error": str(exc)}

    # 3. Synthesize
    final_reply = synthesize(
        user_query=user_query,
        route_result=results.get("route_result"),
        transport_result=results.get("transport_result"),
        hotel_result=results.get("hotel_result"),
        ticket_result=results.get("ticket_result"),
    )

    return {
        **results,
        "final_reply": final_reply,
        "messages": [AIMessage(content=final_reply)],
    }


# ── Graph construction ───────────────────────────────────────────────────

def build_multi_agent_graph():
    """Build the multi-agent StateGraph.

    Graph: supervisor → [parallel specialists → synthesize] → END

    The supervisor node handles the full flow internally (dispatch +
    synthesize), so the graph topology is intentionally simple.
    """
    graph = StateGraph(MultiAgentState)
    graph.add_node("supervisor", supervisor_node)
    graph.set_entry_point("supervisor")
    graph.add_edge("supervisor", END)
    return graph.compile()


_multi_graph = None


def get_multi_agent_graph():
    global _multi_graph
    if _multi_graph is None:
        _multi_graph = build_multi_agent_graph()
    return _multi_graph


def run_multi_agent(
    user_query: str,
    conversation_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the multi-agent graph and return results."""
    graph = get_multi_agent_graph()
    result = graph.invoke({
        "messages": [],
        "user_query": user_query,
        "conversation_state": conversation_state or {},
        "specialist_tasks": [],
        "route_result": None,
        "transport_result": None,
        "hotel_result": None,
        "ticket_result": None,
        "final_reply": "",
    })
    return {
        "reply": result.get("final_reply", ""),
        "tasks_used": result.get("specialist_tasks", []),
        "route_result": result.get("route_result"),
        "transport_result": result.get("transport_result"),
        "hotel_result": result.get("hotel_result"),
        "ticket_result": result.get("ticket_result"),
    }
