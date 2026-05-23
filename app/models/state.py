"""OverallState 定义：包含所有业务字段、控制字段、错误追踪"""

from typing import Annotated, Optional, Literal
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class ErrorItem(TypedDict):
    """单个错误条目，含完整生命周期追踪"""
    error_id: str
    agent: str
    round: int
    category: Literal["typo", "grammar", "punctuation", "terminology",
                       "format", "reference", "fact", "logic", "sensitive",
                       "cross_chapter", "other"]
    severity: Literal["critical", "major", "minor", "info"]
    location: str
    original_text: str
    suggested_fix: str
    status: Literal["new", "confirmed", "fixed", "dismissed"]
    check_count: int


class OverallState(TypedDict):
    # === 会话与身份 ===
    messages: Annotated[list[BaseMessage], add_messages]
    user_id: str
    thread_id: str

    # === 业务数据 ===
    file_path: Optional[str]
    raw_content: str
    metadata: dict
    query: Optional[str]

    # === 审校控制 ===
    current_round: int
    max_rounds: int
    check_level: Literal["quick", "full"]

    # === 审校结果 ===
    errors_round_history: dict[int, list[ErrorItem]]
    all_errors: list[ErrorItem]
    format_suggestions: Optional[str]
    pass_quality: bool
    quality_report: Optional[str]

    # === 检索结果 ===
    internal_answer: Optional[str]
    merged_answer: Optional[str]

    # === Supervisor 控制 ===
    next_agent: Optional[str]
    task_completed: bool
    agent_history: list[str]
    steps_taken: int
    max_agent_steps: int
    need_rerun: bool
    rerun_reason: Optional[str]

    # === 异常与重试 ===
    agent_retries: dict[str, int]
    max_retries_per_agent: int

    # === 长文本分块 ===
    content_slices: list[str]
    current_slice_index: int
    chunk_results: list[dict]
    chunk_total: int

    # === 人工审核 ===
    human_feedback: Optional[str]
    interrupted: bool


def make_initial_state(
    user_id: str = "",
    thread_id: str = "",
    raw_content: str = "",
    check_level: str = "full",
    max_rounds: int = 3,
    query: Optional[str] = None,
) -> OverallState:
    """构造一个干净的初始 State，含默认值"""
    return {
        "messages": [],
        "user_id": user_id,
        "thread_id": thread_id,
        "file_path": None,
        "raw_content": raw_content,
        "metadata": {},
        "query": query,
        "current_round": 0,
        "max_rounds": max_rounds,
        "check_level": check_level,
        "errors_round_history": {},
        "all_errors": [],
        "format_suggestions": None,
        "pass_quality": False,
        "quality_report": None,
        "internal_answer": None,
        "merged_answer": None,
        "next_agent": None,
        "task_completed": False,
        "agent_history": [],
        "steps_taken": 0,
        "max_agent_steps": 30,
        "need_rerun": False,
        "rerun_reason": None,
        "agent_retries": {},
        "max_retries_per_agent": 2,
        "content_slices": [],
        "current_slice_index": 0,
        "chunk_results": [],
        "chunk_total": 0,
        "human_feedback": None,
        "interrupted": False,
    }
