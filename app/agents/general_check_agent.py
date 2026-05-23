"""GeneralCheckAgent：一校环节，检出错别字、语法、标点等通用错误"""

import json
import uuid

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from app.core.decorators import agent_executor
from app.core.llm import get_review_llm
from app.core.document import doc_processor
from app.models.state import OverallState


@agent_executor(max_retries=2)
def general_check_agent(state: OverallState) -> dict:
    """
    一校：检出错别字、语法、标点、敏感信息、逻辑序号等通用错误。
    严格程度随 current_round 变化。
    """
    current_round = state.get("current_round", 1)
    content = state.get("raw_content", "")
    slices = state.get("content_slices", [])
    slice_idx = state.get("current_slice_index", 0)
    chunk_results = list(state.get("chunk_results", []))

    # 分块处理
    if slices and slice_idx < len(slices):
        chunk = slices[slice_idx]
        llm = get_review_llm()

        severity_map = {1: "high", 2: "medium", 3: "low"}
        strictness = severity_map.get(current_round, "medium")

        resp = llm.invoke([
            SystemMessage(
                content=f"你是一个专业的图书校对专家（第{current_round}校，严格程度: {strictness}）。\n"
                        f"请严格检查以下文本中的：\n"
                        f"1. 错别字（如\"企图\"应为\"试图\"）\n"
                        f"2. 语法错误\n"
                        f"3. 标点符号错误\n"
                        f"4. 敏感信息\n"
                        f"5. 逻辑序号错误\n\n"
                        f"第{current_round}校{'重点关注高危错误' if current_round >= 3 else '需全面检查'}。\n\n"
                        f"注意：\n"
                        f"- 错别字和语法错误必须报告\n"
                        f"- 风格化问题（如\"和\"与\"并\"的选择）不算错误，不要报告\n"
                        f"- 标点仅报告明显错误\n"
                        f"- 确定错误标记为 major，不确定的标记为 minor\n\n"
                        f"请以 JSON 格式输出错误列表，格式为：\n"
                        f'{{"errors": [{{"location": "段落位置", "original_text": "原文", '
                        f'"suggested_fix": "建议修改", "category": "typo|grammar|punctuation|sensitive|logic", '
                        f'"severity": "critical|major|minor"}}]}}\n'
                        f"没有错误则返回 {{\"errors\": []}}"
            ),
            HumanMessage(content=chunk),
        ])

        # 解析 LLM 输出
        errors = _parse_errors(resp.content, "general_check_agent", current_round)
        chunk_results.append({"slice_index": slice_idx, "errors": errors})

        next_idx = slice_idx + 1
        is_last = next_idx >= len(slices)

        if not is_last:
            return {
                "chunk_results": chunk_results,
                "current_slice_index": next_idx,
                "agent_history": state.get("agent_history", []) + [f"general_check_agent_chunk_{slice_idx}"],
            }

        # 所有分块处理完毕，合并
        merged = doc_processor.merge_chunk_results(chunk_results)
    else:
        # 无分块，直接处理全文
        llm = get_review_llm()
        resp = llm.invoke([
            SystemMessage(
                content=f"你是一个专业的图书校对专家（第{current_round}校）。\n"
                        f"请检查全文中的错别字、语法错误、标点符号错误、敏感信息、逻辑序号错误。\n"
                        f"注意：只报告真正的错误，风格差异不算错误。\n"
                        f'以 JSON 格式输出：{{"errors": [{{"original_text": "原文", '
                        f'"suggested_fix": "修改建议", "category": "typo|grammar|punctuation|sensitive|logic", '
                        f'"severity": "major|minor"}}]}}'
            ),
            HumanMessage(content=content),
        ])
        merged = _parse_errors(resp.content, "general_check_agent", current_round)

    # 合并到 errors_round_history
    round_history = dict(state.get("errors_round_history", {}))
    round_history[current_round] = round_history.get(current_round, []) + merged

    total = len(merged)
    return {
        "errors_round_history": round_history,
        "all_errors": state.get("all_errors", []) + merged,
        "chunk_results": [],
        "content_slices": [],          # 清空分块，防止 Supervisor 再次路由回来
        "current_slice_index": 0,
        "messages": [AIMessage(content=f"[GeneralCheck] 第{current_round}校完成，发现{total}个通用错误")],
        "agent_history": state.get("agent_history", []) + ["general_check_agent"],
    }


def _parse_errors(text: str, agent: str, current_round: int) -> list[dict]:
    """解析 LLM 返回的 JSON 错误列表（含去重）"""
    try:
        json_start = text.find('{')
        json_end = text.rfind('}')
        if json_start >= 0 and json_end > json_start:
            json_str = text[json_start:json_end + 1]
            data = json.loads(json_str)
            errors = data.get("errors", [])
        else:
            return []
    except (json.JSONDecodeError, TypeError):
        return []

    seen_texts = set()
    result = []
    for err in errors:
        original = err.get("original_text", "")
        if not original or original in seen_texts:
            continue
        seen_texts.add(original)
        result.append({
            "error_id": str(uuid.uuid4())[:8],
            "agent": agent,
            "round": current_round,
            "category": err.get("category", "other"),
            "severity": err.get("severity", "minor"),
            "location": err.get("location", ""),
            "original_text": original,
            "suggested_fix": err.get("suggested_fix", ""),
            "status": "new",
            "check_count": 1,
        })
    return result
