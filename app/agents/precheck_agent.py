"""PrecheckAgent：快速预审稿件质量和结构完整性"""

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from app.core.decorators import agent_executor
from app.core.llm import get_light_llm
from app.models.state import OverallState


@agent_executor(max_retries=2)
def precheck_agent(state: OverallState) -> dict:
    """快速预审：检查稿件结构完整性、合规性，输出 pass_quality 标志"""
    content = state.get("raw_content", "")
    if not content:
        return {
            "pass_quality": False,
            "messages": [AIMessage(content="[Precheck] 稿件内容为空")],
            "agent_history": state.get("agent_history", []) + ["precheck_agent"],
        }

    llm = get_light_llm()
    resp = llm.invoke([
        SystemMessage(
            content="你是一个图书审校预审专家。请快速检查稿件的：\n"
                    "1. 结构完整性（是否有标题、段落完整）\n"
                    "2. 基本合规性（无明显乱码、格式异常）\n"
                    "3. 内容质量初步评估\n\n"
                    "请以 JSON 格式输出，包含字段：\n"
                    "- pass: bool（是否通过预审）\n"
                    "- reason: str（通过或不通过的原因）\n"
                    "- word_count: int（估算字数）\n"
                    "- has_title: bool\n"
                    "- issues: list[str]（发现的问题列表，最多3条）"
        ),
        HumanMessage(content=f"稿件内容：\n{content[:3000]}"),
    ])

    msg_text = f"[Precheck] {resp.content}"
    # 尝试从输出解析 pass 标志，默认通过
    pass_quality = True
    if '"pass": false' in resp.content or "'pass': False" in resp.content:
        pass_quality = False
    if '"pass": False' in resp.content:
        pass_quality = False

    return {
        "pass_quality": pass_quality,
        "messages": [AIMessage(content=msg_text)],
        "agent_history": state.get("agent_history", []) + ["precheck_agent"],
    }
