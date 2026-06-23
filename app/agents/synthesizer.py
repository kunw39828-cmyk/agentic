"""Synthesizer agent — merges parallel specialist results into one reply."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import settings

SYNTHESIZER_SYSTEM = """你是"驴蛋儿"的总结助手。你的任务是把多个专家的搜索结果合并成一条连贯的回复。

规则：
1. 用大学生的口吻，口语化、接地气，像靠谱学长学姐聊天
2. 如果只有一个专家的结果，直接使用那个结果
3. 如果多个专家都有结果，按重要性排列：交通 > 住宿 > 路线 > 门票
4. 每个部分用 2-4 句概括，总体不超过 12 句
5. 突出省钱建议和性价比选择
6. 不要暴露"专家1""工具调用"这些技术词
7. 不要用 markdown 格式，纯文本输出
"""


def _get_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.model_name,
        api_key=settings.openai_api_key,
        base_url=settings.openai_api_base,
        temperature=0.3,
    )


def synthesize(
    user_query: str,
    route_result: dict[str, Any] | None = None,
    transport_result: dict[str, Any] | None = None,
    hotel_result: dict[str, Any] | None = None,
    ticket_result: dict[str, Any] | None = None,
) -> str:
    """Combine 1-4 specialist results into a single user-facing reply.

    If only one specialist was invoked, returns its text directly.
    If multiple, uses LLM to merge.
    """
    active = _collect_active(route_result, transport_result, hotel_result, ticket_result)

    if not active:
        return "这个我暂时没搜到结果，要不换个说法再试试？"

    if len(active) == 1:
        # Single specialist — return its text directly
        return active[0][1].get("text", "") or "搜到了结果但有点问题，你再说一遍试试？"

    # Multiple specialists — use LLM to synthesize
    return _llm_synthesize(user_query, active)


def _collect_active(*results) -> list[tuple[str, dict[str, Any]]]:
    """Collect non-None, non-empty specialist results."""
    labels = ["路线规划", "交通票务", "酒店住宿", "景点门票"]
    active = []
    for label, result in zip(labels, results):
        if result and (result.get("text") or result.get("tool_results")):
            active.append((label, result))
    return active


def _llm_synthesize(user_query: str, active: list[tuple[str, dict[str, Any]]]) -> str:
    parts = []
    for label, result in active:
        text = result.get("text", "")
        if text:
            parts.append(f"【{label}专家的结果】\n{text}")

    combined = "\n\n".join(parts)
    llm = _get_llm()

    try:
        resp = llm.invoke([
            SystemMessage(content=SYNTHESIZER_SYSTEM),
            HumanMessage(content=f"用户原始需求：{user_query}\n\n各专家的搜索结果：\n{combined}\n\n请合并成一条连贯的回复。"),
        ])
        return resp.content if isinstance(resp.content, str) else str(resp.content)
    except Exception:
        # Fallback: simple concatenation
        lines = []
        for label, result in active:
            text = result.get("text", "")
            if text:
                lines.append(f"📌 {label}：\n{text}")
        return "\n\n".join(lines)
