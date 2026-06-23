"""Multi-agent orchestration for 驴蛋儿.

Supervisor + parallel Specialist pattern:
  Supervisor parses intent → dispatches specialists in parallel
  → Synthesizer merges results → unified reply.

Usage:
  from app.agents import get_multi_agent_graph, run_multi_agent
  result = run_multi_agent("北京去武汉，帮我规划路线+搜机票")
"""

from app.agents.supervisor import (
    build_multi_agent_graph,
    get_multi_agent_graph,
    run_multi_agent,
)

__all__ = [
    "build_multi_agent_graph",
    "get_multi_agent_graph",
    "run_multi_agent",
]
