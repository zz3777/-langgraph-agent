"""FullCheckAgent：三校，知识性错误、事实核查、跨章节一致性"""

import json
import uuid

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from app.core.decorators import agent_executor
from app.core.llm import get_review_llm
from app.core.document import doc_processor
from app.models.state import OverallState


@agent_executor(max_retries=2)
def full_check_agent(state: OverallState) -> dict:
    """
    三校：知识性错误、事实核查、跨章节一致性检查。
    使用分块+滑动窗口方式处理长文本。
    """
    current_round = state.get("current_round", 1)
    content = state.get("raw_content", "")
    slices = state.get("content_slices", [])
    slice_idx = state.get("current_slice_index", 0)
    chunk_results = list(state.get("chunk_results", []))
    existing_errors = state.get("all_errors", [])
    existing_texts = {e.get("original_text", "") for e in existing_errors}

    llm = get_review_llm()

    if slices and slice_idx < len(slices):
        chunk = slices[slice_idx]

        # 对于跨章节一致性，传入前一块的末尾作为上下文
        context = ""
        if slice_idx > 0:
            context = slices[slice_idx - 1][-300:]

        resp = llm.invoke([
            SystemMessage(
                content=f"你是一个高级图书审校专家（终校/第{current_round}校）。\n"
                        f"请检查：\n"
                        f"1. 知识性错误（概念、数据、日期等是否准确）\n"
                        f"2. 事实核查（历史事件、人物、地名等）\n"
                        f"3. 前后矛盾（与上一段上下文对比）\n\n"
                        f"注意：不要重复检查错别字、语法等基础错误。\n"
                        f"重点报告 critical 和 major 级别的问题。\n\n"
                        f"以 JSON 格式输出：\n"
                        f'{{"errors": [{{"location": "位置", "original_text": "原文", '
                        f'"suggested_fix": "建议修改", '
                        f'"category": "fact|cross_chapter|knowledge", '
                        f'"severity": "critical|major|minor"}}]}}'
            ),
            HumanMessage(
                content=f"{'【上一段末尾上下文】' + context + '\n\n' if context else ''}"
                        f"【当前检查内容】\n{chunk}"
            ),
        ])

        errors = _parse_errors(resp.content, "full_check_agent", current_round)
        chunk_results.append({"slice_index": slice_idx, "errors": errors})

        next_idx = slice_idx + 1
        if next_idx < len(slices):
            return {
                "chunk_results": chunk_results,
                "current_slice_index": next_idx,
                "agent_history": state.get("agent_history", []) + [f"full_check_agent_chunk_{slice_idx}"],
            }

        # 所有分块处理完毕，合并去重
        merged = doc_processor.merge_chunk_results(chunk_results)
    else:
        resp = llm.invoke([
            SystemMessage(
                content=f"你是一个高级图书审校专家（终校/第{current_round}校）。\n"
                        f"请检查知识性错误、事实核查、前后矛盾。\n"
                        f'以 JSON 格式输出：{{"errors": [{{"original_text": "原文", '
                        f'"suggested_fix": "修改建议", "category": "fact|cross_chapter|knowledge", '
                        f'"severity": "critical|major"}}]}}'
            ),
            HumanMessage(content=content[:4000]),
        ])
        merged = _parse_errors(resp.content, "full_check_agent", current_round)

    # 与已有错误去重
    new_errors = [e for e in merged if e.get("original_text", "") not in existing_texts]
    if slices:
        new_errors = [e for e in new_errors if e.get("original_text", "") not in
                      {e2.get("original_text", "") for chunk in chunk_results[:-1]
                       for e2 in chunk.get("errors", [])}]

    round_history = dict(state.get("errors_round_history", {}))
    round_history[current_round] = round_history.get(current_round, []) + new_errors

    return {
        "errors_round_history": round_history,
        "all_errors": existing_errors + new_errors,
        "chunk_results": [],
        "content_slices": [],          # 清空分块，防止循环
        "current_slice_index": 0,
        "messages": [AIMessage(content=f"[FullCheck] 第{current_round}校完成，发现{len(new_errors)}个知识性/一致性问题")],
        "agent_history": state.get("agent_history", []) + ["full_check_agent"],
    }


def _parse_errors(text: str, agent: str, current_round: int) -> list[dict]:
    try:
        json_start = text.find('{')
        json_end = text.rfind('}')
        if json_start >= 0 and json_end > json_start:
            data = json.loads(text[json_start:json_end + 1])
            raw = data.get("errors", [])
        else:
            return []
    except (json.JSONDecodeError, TypeError):
        return []

    seen_texts = set()
    result = []
    for err in raw:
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
