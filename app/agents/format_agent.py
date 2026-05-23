"""FormatAgent：统一体例格式，输出结构化格式建议"""

import json

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from app.core.decorators import agent_executor
from app.core.llm import get_light_llm
from app.models.state import OverallState


@agent_executor(max_retries=2)
def format_agent(state: OverallState) -> dict:
    """
    统一体例：全角/半角、标题层级、行距、段落缩进等。
    输出结构化格式标注建议（不修改 raw_content）。
    """
    content = state.get("raw_content", "")
    llm = get_light_llm()

    resp = llm.invoke([
        SystemMessage(
            content="你是一个图书排版格式专家。请检查以下稿件并输出格式建议。\n\n"
                    "检查项：\n"
                    "1. 全角/半角符号是否统一（中文应使用全角标点）\n"
                    "2. 标题层级是否连续（如一级→二级，不跳级）\n"
                    "3. 段落缩进是否一致\n"
                    "4. 数字/英文与中文之间的空格是否规范\n"
                    "5. 行距、字间距是否有明显异常\n\n"
                    "以 JSON 格式输出：\n"
                    '{"format_issues": [{"location": "位置", "type": "全角半角|标题层级|缩进|间距", '
                    '"description": "问题描述", "suggestion": "修改建议"}],\n'
                    '"overall_assessment": "总体格式评价"}'
        ),
        HumanMessage(content=content[:4000]),
    ])

    # 解析 JSON
    format_suggestions = resp.content
    try:
        json_start = resp.content.find('{')
        json_end = resp.content.rfind('}')
        if json_start >= 0 and json_end > json_start:
            data = json.loads(resp.content[json_start:json_end + 1])
            issues = data.get("format_issues", [])
            issue_count = len(issues)
        else:
            issue_count = 0
    except (json.JSONDecodeError, TypeError):
        issue_count = 0

    return {
        "format_suggestions": format_suggestions,
        "messages": [AIMessage(content=f"[Format] 格式检查完成，发现{issue_count}个格式问题")],
        "agent_history": state.get("agent_history", []) + ["format_agent"],
    }
