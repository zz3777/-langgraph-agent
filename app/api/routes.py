"""FastAPI 路由实现"""

import uuid

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage, AIMessage

from app.api.schemas import (
    ReviewRequest, ReviewResponse, RetrieveRequest, RetrieveResponse,
    ResumeRequest, MessageItem, ErrorItemOut, MemoryUpdateRequest,
)
from app.core.graph import app
from app.store.file_manager import FileManager
from app.store.sqlite_store import memory_store
from app.models.state import make_initial_state

router = APIRouter(prefix="/api/v1")


def _messages_to_items(messages) -> list[MessageItem]:
    """将 LangChain BaseMessage 列表转为普通 dict"""
    items = []
    for m in messages:
        role = "assistant"
        if hasattr(m, "type"):
            if m.type == "human":
                role = "user"
            elif m.type == "system":
                role = "system"
        items.append(MessageItem(role=role, content=str(m.content)))
    return items


def _errors_to_items(errors: list[dict]) -> list[ErrorItemOut]:
    """错误列表转为输出格式"""
    return [ErrorItemOut(
        error_id=e.get("error_id", ""),
        agent=e.get("agent", ""),
        round=e.get("round", 0),
        category=e.get("category", "other"),
        severity=e.get("severity", "minor"),
        location=e.get("location", ""),
        original_text=e.get("original_text", ""),
        suggested_fix=e.get("suggested_fix", ""),
        status=e.get("status", "new"),
    ) for e in (errors or [])]


@router.post("/review", response_model=ReviewResponse)
async def start_review(req: ReviewRequest):
    """启动稿件审校工作流"""
    thread_id = f"review_{uuid.uuid4().hex[:12]}"

    # 保存稿件到文件
    FileManager.save_manuscript(thread_id, req.content)

    # 构造初始状态
    initial = make_initial_state(
        user_id=req.user_id,
        thread_id=thread_id,
        raw_content=req.content,
        check_level=req.check_level,
        max_rounds=req.max_rounds,
    )

    config = {"configurable": {"thread_id": thread_id}}

    # 执行图（同步执行，不支持流式）
    try:
        final_state = app.invoke(initial, config)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"审校执行失败: {str(e)}")

    return ReviewResponse(
        thread_id=thread_id,
        task_completed=final_state.get("task_completed", False),
        current_round=final_state.get("current_round", 0),
        pass_quality=final_state.get("pass_quality", False),
        quality_report=final_state.get("quality_report"),
        errors=_errors_to_items(final_state.get("all_errors", [])),
        messages=_messages_to_items(final_state.get("messages", [])),
        interrupted=final_state.get("interrupted", False),
    )


@router.post("/retrieve", response_model=RetrieveResponse)
async def retrieve(req: RetrieveRequest):
    """启动资料检索工作流"""
    thread_id = f"retrieve_{uuid.uuid4().hex[:12]}"

    initial = make_initial_state(
        user_id=req.user_id,
        thread_id=thread_id,
        query=req.query,
    )

    config = {"configurable": {"thread_id": thread_id}}

    try:
        final_state = app.invoke(initial, config)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"检索执行失败: {str(e)}")

    return RetrieveResponse(
        thread_id=thread_id,
        query=req.query,
        answer=final_state.get("merged_answer", "") or final_state.get("internal_answer", ""),
        messages=_messages_to_items(final_state.get("messages", [])),
    )


@router.post("/resume", response_model=ReviewResponse)
async def resume_session(req: ResumeRequest):
    """恢复中断的审校会话"""
    config = {"configurable": {"thread_id": req.thread_id}}

    try:
        final_state = app.invoke(None, config)
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"会话不存在或恢复失败: {str(e)}")

    return ReviewResponse(
        thread_id=req.thread_id,
        task_completed=final_state.get("task_completed", False),
        current_round=final_state.get("current_round", 0),
        pass_quality=final_state.get("pass_quality", False),
        quality_report=final_state.get("quality_report"),
        errors=_errors_to_items(final_state.get("all_errors", [])),
        messages=_messages_to_items(final_state.get("messages", [])),
        interrupted=final_state.get("interrupted", False),
    )


@router.post("/memory/set")
async def set_memory(req: MemoryUpdateRequest):
    """更新用户长期记忆"""
    memory_store.set_user_memory(req.user_id, req.key, req.value)
    return {"status": "ok"}


@router.get("/memory/{user_id}/{key}")
async def get_memory(user_id: str, key: str):
    """读取用户长期记忆"""
    value = memory_store.get_user_memory(user_id, key)
    return {"user_id": user_id, "key": key, "value": value}


@router.get("/memory/{user_id}")
async def list_memories(user_id: str):
    """列出用户所有长期记忆"""
    memories = memory_store.get_all_user_memories(user_id)
    return {"user_id": user_id, "memories": memories}


@router.get("/health")
async def health():
    """健康检查"""
    return {"status": "ok", "service": "claude-read"}
