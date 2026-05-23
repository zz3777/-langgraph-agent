"""ProfessionalCheckAgent：二校，检查参考文献、术语规范、法规引文"""

import json
import uuid

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from app.core.decorators import agent_executor
from app.core.llm import get_review_llm
from app.models.state import OverallState


@agent_executor(max_retries=2)
def professional_check_agent(state: OverallState) -> dict:
    """
    二校：参考文献格式与真实性、专业术语规范、法律法规引文准确性。
    不重复检出一校已发现的错误。
    """
    current_round = state.get("current_round", 1)
    content = state.get("raw_content", "")
    existing_errors = state.get("all_errors", [])

    llm = get_review_llm()
    resp = llm.invoke([
        SystemMessage(
            content=f"你是一个专业图书审校专家（第{current_round}校）。请检查：\n"
                    f"1. 参考文献格式是否规范（作者、标题、期刊、年份等）\n"
                    f"2. 专业术语使用是否准确一致\n"
                    f"3. 法律法规引文是否准确\n\n"
                    f"注意：不要重复检查错别字、语法、标点等通用错误（已由其他环节处理）。\n\n"
                    f"以 JSON 格式输出：\n"
                    f'{{"errors": [{{"location": "位置", "original_text": "原文", '
                    f'"suggested_fix": "建议修改", '
                    f'"category": "reference|terminology|legal_citation", '
                    f'"severity": "critical|major|minor"}}]}}'
        ),
        HumanMessage(content=content[:4000]),
    ])

    errors = _parse_errors(resp.content, "professional_check_agent", current_round)

    # 与已有错误去重（基于原文去重）
    existing_texts = {e.get("original_text", "") for e in existing_errors}
    new_errors = [e for e in errors if e["original_text"] not in existing_texts]

    round_history = dict(state.get("errors_round_history", {}))
    round_history[current_round] = round_history.get(current_round, []) + new_errors

    return {
        "errors_round_history": round_history,
        "all_errors": existing_errors + new_errors,
        "messages": [AIMessage(content=f"[ProfessionalCheck] 第{current_round}校完成，发现{len(new_errors)}个专业问题")],
        "agent_history": state.get("agent_history", []) + ["professional_check_agent"],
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
