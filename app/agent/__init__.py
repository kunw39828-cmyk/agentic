"""Agent package exports."""

__all__ = ["AgentReply", "LvdanerAgent", "create_agent"]


def __getattr__(name: str):
    if name in __all__:
        from app.agent.core import AgentReply, LvdanerAgent, create_agent

        exports = {
            "AgentReply": AgentReply,
            "LvdanerAgent": LvdanerAgent,
            "create_agent": create_agent,
        }
        return exports[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = ["AgentReply", "LvdanerAgent", "create_agent"]
