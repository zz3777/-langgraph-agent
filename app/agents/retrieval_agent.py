"""RetrievalAgent：资料检索工作流"""

from langchain_core.messages import AIMessage

from app.core.decorators import agent_executor
from app.core.retrieval import retrieval_pipeline
from app.models.state import OverallState


@agent_executor(max_retries=2)
def retrieval_agent(state: OverallState) -> dict:
    """
    资料检索：解析查询意图，检索内部+外部资源，生成结构化答案。
    """
    query = state.get("query", "")
    # 如果 query 为空，从最近一条用户消息提取
    if not query:
        messages = state.get("messages", [])
        for msg in reversed(messages):
            if hasattr(msg, "type") and msg.type == "human":
                query = msg.content
                break
        if not query:
            return {
                "messages": [AIMessage(content="[Retrieval] 未提供查询内容")],
                "agent_history": state.get("agent_history", []) + ["retrieval_agent"],
                "task_completed": True,
            }

    # 执行检索
    fused = retrieval_pipeline.retrieve(query)
    answer = retrieval_pipeline.generate_answer(query, fused)

    return {
        "query": query,
        "internal_answer": fused.get("items", [{}])[0].get("content", "") if fused.get("items") else "",
        "merged_answer": answer,
        "task_completed": True,
        "messages": [AIMessage(content=f"[Retrieval] 检索完成\n\n{answer}")],
        "agent_history": state.get("agent_history", []) + ["retrieval_agent"],
    }
