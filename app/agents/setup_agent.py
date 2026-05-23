"""SetupAgent：初始化审校参数，加载稿件"""

import uuid

from langchain_core.messages import AIMessage

from app.core.decorators import agent_executor
from app.core.document import doc_processor
from app.core.llm import get_light_llm
from app.models.state import OverallState


@agent_executor(max_retries=2)
def setup_agent(state: OverallState) -> dict:
    """
    初始化审校参数：
    - 首次执行：设置 current_round = 1，拆分稿件
    - 被质量门禁退回（need_rerun）：递增校次或重置
    """
    current_round = state.get("current_round", 0)
    need_rerun = state.get("need_rerun", False)
    max_rounds = state.get("max_rounds", 3)
    content = state.get("raw_content", "")

    if need_rerun:
        # 质量门禁退回
        if current_round >= max_rounds:
            # 已达最大校次，强制结束
            return {
                "task_completed": True,
                "messages": [AIMessage(content=f"[Setup] 已达最大校次({max_rounds})，强制结束审校")],
                "agent_history": state.get("agent_history", []) + ["setup_agent"],
                "need_rerun": False,
            }
        # 进入下一校次
        current_round += 1
        msg = f"[Setup] 进入第{current_round}校"
    else:
        # 首次执行
        current_round = 1
        msg = f"[Setup] 初始化完成，开始第{current_round}校"

    # 拆分长文本
    slices = doc_processor.split_text(content)

    return {
        "current_round": current_round,
        "content_slices": slices,
        "current_slice_index": 0,
        "chunk_results": [],
        "chunk_total": len(slices),
        "need_rerun": False,
        "rerun_reason": None,
        "messages": [AIMessage(content=msg)],
        "agent_history": state.get("agent_history", []) + ["setup_agent"],
    }
