"""LangGraph 图构建与编译"""

import sqlite3

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver

from app.models.state import OverallState
from app.models.config import settings
from app.agents import AGENT_MAP
from app.agents.supervisor import supervisor_node


def build_graph() -> StateGraph:
    """
    构建审校与检索多 Agent 图。
    结构：supervisor → [workers] → supervisor（闭环），直到 FINISH → END。
    """
    builder = StateGraph(OverallState)

    # 注册节点
    builder.add_node("supervisor", supervisor_node)
    for name, func in AGENT_MAP.items():
        builder.add_node(name, func)

    # 入口
    builder.set_entry_point("supervisor")

    # Supervisor → Worker 条件路由
    def route_from_supervisor(state: OverallState) -> str:
        next_agent = state.get("next_agent", "FINISH")
        if next_agent == "FINISH":
            return "FINISH"
        # 验证 Agent 是否存在
        if next_agent in AGENT_MAP:
            return next_agent
        return "FINISH"

    builder.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {name: name for name in AGENT_MAP} | {"FINISH": END},
    )

    # 每个 Worker → 回到 Supervisor
    for name in AGENT_MAP:
        builder.add_edge(name, "supervisor")

    return builder


def compile_graph() -> StateGraph:
    """编译图并附加 Checkpointer"""
    builder = build_graph()
    conn = sqlite3.connect(settings.checkpoint_db, check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    return builder.compile(checkpointer=checkpointer)


# 全局编译好的图
app = compile_graph()
