"""QualityGateAgent：综合评估错误列表，决定是否通过质量门禁"""

from langchain_core.messages import AIMessage

from app.core.decorators import agent_executor
from app.models.state import OverallState


@agent_executor(max_retries=2)
def quality_gate_agent(state: OverallState) -> dict:
    """
    综合所有错误列表，根据错误数量、严重程度、当前校次判断是否通过。
    - 通过 → task_completed = True
    - 不通过 → need_rerun = True，决定退回 SetupAgent
    """
    current_round = state.get("current_round", 1)
    max_rounds = state.get("max_rounds", 3)
    all_errors = state.get("all_errors", [])

    # 按严重级别分类
    critical = [e for e in all_errors if e.get("severity") == "critical"]
    major = [e for e in all_errors if e.get("severity") == "major"]
    minor = [e for e in all_errors if e.get("severity") == "minor"]

    # 本轮新发现的错误
    round_history = state.get("errors_round_history", {})
    round_errors = round_history.get(current_round, [])

    # 决策逻辑（仅基于 critical + major 级别，minor 不计入质量门禁）
    should_pass = True
    reasons = []

    if current_round <= 2 and len(critical) > 0:
        should_pass = False
        reasons.append(f"存在{len(critical)}个严重错误")

    if current_round <= 1 and len(major) > 15:
        should_pass = False
        reasons.append(f"第{current_round}校存在{len(major)}个主要错误（一校阈值15）")

    if current_round == 2 and len(critical) + len(major) > 10:
        should_pass = False
        reasons.append(f"第{current_round}校存在{len(critical)+len(major)}个严重/主要错误（二校阈值10）")

    if current_round >= 3 and (critical or len(major) > 3):
        should_pass = False
        reasons.append(f"终校仍存在{len(critical)}个严重、{len(major)}个主要错误，建议退回重审")

    # 组装报告
    report = (
        f"质量门禁评估（第{current_round}校/共{max_rounds}校）\n"
        f"错误统计：严重{len(critical)}个，主要{len(major)}个，次要{len(minor)}个\n"
        f"本轮新增：{len(round_errors)}个\n"
        f"判决：{'通过' if should_pass else '不通过'}\n"
    )
    if reasons:
        report += "原因：\n" + "\n".join(f"- {r}" for r in reasons)

    if should_pass:
        return {
            "pass_quality": True,
            "task_completed": True,
            "quality_report": report,
            "messages": [AIMessage(content=f"[QualityGate] 审校通过\n{report}")],
            "agent_history": state.get("agent_history", []) + ["quality_gate_agent"],
        }

    # 不通过：是否需要重置校次
    need_rerun = current_round >= max_rounds
    rerun_reason = "; ".join(reasons) if reasons else "质量不达标"

    return {
        "pass_quality": False,
        "task_completed": False,
        "need_rerun": need_rerun,
        "rerun_reason": rerun_reason,
        "quality_report": report,
        "messages": [AIMessage(content=f"[QualityGate] 审校未通过\n{report}")],
        "agent_history": state.get("agent_history", []) + ["quality_gate_agent"],
    }
