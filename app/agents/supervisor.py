"""Supervisor 节点：规则为主 + LLM 兜底的混合决策"""

import json

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from app.core.llm import get_light_llm
from app.models.state import OverallState
from app.agents import AGENT_MAP


def route_by_rules(state: OverallState) -> str | None:
    """
    基于规则的确定性路由。
    返回 next_agent 名称，或 None（规则无法决策时交给 LLM）。
    """
    steps_taken = state.get("steps_taken", 0)
    max_steps = state.get("max_agent_steps", 30)
    task_completed = state.get("task_completed", False)
    history = state.get("agent_history", [])

    # 规则1：达到最大步数
    if steps_taken >= max_steps:
        return "FINISH"

    # 规则2：任务已完成
    if task_completed:
        return "FINISH"

    # 规则3：Agent 重试超限 → 跳过
    if history:
        last_agent = history[-1]
        # 去除 chunk 后缀
        last_agent_base = last_agent.replace("_chunk_", "_agent_chunk_").rsplit("_chunk_", 1)[0] if "_chunk_" in last_agent else last_agent
        retries = state.get("agent_retries", {}).get(last_agent_base, 0)
        max_retries = state.get("max_retries_per_agent", 2)
        if retries >= max_retries:
            # 跳过失败的 Agent，走下一个
            pass  # 由后续规则处理

    # 规则4：检测到检索意图（query 非空，且没有审校历史）
    query = state.get("query", "")
    if query and not history:
        return "retrieval_agent"

    # 规则5：根据 agent_history 顺序路由
    if not history:
        return "setup_agent"

    last = history[-1]

    # 处理分块后缀
    def base_name(name: str) -> str:
        if "_chunk_" in name:
            return name.rsplit("_chunk_", 1)[0]
        return name

    last_base = base_name(last)

    if last_base == "setup_agent":
        return "precheck_agent"

    if last_base == "precheck_agent":
        check_level = state.get("check_level", "full")
        if check_level == "quick" and state.get("pass_quality", False):
            return "quality_gate_agent"
        return "general_check_agent"

    if last_base in ("general_check_agent",):
        # 如果还在分块中，检查是否应继续
        slice_idx = state.get("current_slice_index", 0)
        slices = state.get("content_slices", [])
        if slices and slice_idx < len(slices):
            return "general_check_agent"
        return "format_agent"

    if last_base == "format_agent":
        return "professional_check_agent"

    if last_base == "professional_check_agent":
        return "full_check_agent"

    if last_base in ("full_check_agent",):
        slice_idx = state.get("current_slice_index", 0)
        slices = state.get("content_slices", [])
        if slices and slice_idx < len(slices):
            return "full_check_agent"
        return "quality_gate_agent"

    if last_base == "quality_gate_agent":
        pass_quality = state.get("pass_quality", False)
        need_rerun = state.get("need_rerun", False)
        if pass_quality:
            return "FINISH"
        if need_rerun:
            # 重置校次（已达最大校次仍不通过）
            return "FINISH"
        # 退回 setup 进入下一校次
        return "setup_agent"

    if last_base == "retrieval_agent":
        return "FINISH"

    return None


def validate_agent_name(name: str) -> str:
    """验证 Agent 名称合法性"""
    valid = set(AGENT_MAP.keys()) | {"FINISH"}
    if name in valid:
        return name
    return "FINISH"  # 非法名称直接结束


def _rule_based_fallback(state: OverallState) -> str:
    """当 LLM 输出非法时的兜底路由"""
    history = state.get("agent_history", [])
    if not history:
        return "setup_agent"
    # 如果已经执行过步骤但无法决定，安全结束
    return "FINISH"


def supervisor_node(state: OverallState) -> dict:
    """Supervisor 节点：规则优先，LLM 兜底"""
    steps_taken = state.get("steps_taken", 0) + 1

    # 消息剪枝
    from app.core.message import prune_messages
    messages = prune_messages(state.get("messages", []))

    # 第一步：规则路由
    rule_result = route_by_rules(state)
    if rule_result:
        if rule_result == "FINISH":
            return {
                "next_agent": "FINISH",
                "steps_taken": steps_taken,
                "task_completed": True,
            }
        return {
            "next_agent": rule_result,
            "steps_taken": steps_taken,
        }

    # 第二步：LLM 兜底（仅处理规则无法覆盖的边界情况）
    llm = get_light_llm()
    agent_descriptions = "\n".join(
        f"- {name}: {func.__doc__ or '无描述'}"
        for name, func in AGENT_MAP.items()
    )

    resp = llm.invoke([
        SystemMessage(
            content="你是一个工作流调度器。根据当前状态，选择下一步调用的 Agent。\n\n"
                    "可用 Agent:\n" + agent_descriptions + "\n\n"
                    "当前状态摘要:\n"
                    f"- 已执行步骤: {state.get('agent_history', [])}\n"
                    f"- 当前校次: {state.get('current_round', 0)}\n"
                    f"- 任务完成: {state.get('task_completed', False)}\n\n"
                    "请只输出 Agent 名称或 FINISH。"
        ),
        HumanMessage(content="下一步调用的 Agent 是？"),
    ])

    llm_decision = resp.content.strip()
    validated = validate_agent_name(llm_decision)
    if validated == "FINISH" and not state.get("task_completed", False):
        # LLM 说结束但任务实际未完成 → 规则兜底
        validated = _rule_based_fallback(state)

    return {
        "next_agent": validated,
        "steps_taken": steps_taken,
    }
