"""FastAPI 请求/响应模型"""

from pydantic import BaseModel, Field
from typing import Optional, Literal


class ReviewRequest(BaseModel):
    """审校请求"""
    user_id: str = Field(default="default_user", description="用户ID")
    content: str = Field(..., description="稿件内容")
    check_level: Literal["quick", "full"] = Field(default="full", description="检查级别")
    max_rounds: int = Field(default=3, ge=1, le=5, description="最大校次")


class RetrieveRequest(BaseModel):
    """检索请求"""
    user_id: str = Field(default="default_user", description="用户ID")
    query: str = Field(..., description="查询内容")
    source: str = Field(default="auto", description="检索来源")


class ResumeRequest(BaseModel):
    """恢复会话请求"""
    thread_id: str = Field(..., description="会话ID")


class MessageItem(BaseModel):
    """消息项"""
    role: str
    content: str


class ErrorItemOut(BaseModel):
    """错误条目（输出）"""
    error_id: str
    agent: str
    round: int
    category: str
    severity: str
    location: str
    original_text: str
    suggested_fix: str
    status: str


class ReviewResponse(BaseModel):
    """审校响应"""
    thread_id: str
    task_completed: bool
    current_round: int
    pass_quality: bool
    quality_report: Optional[str] = None
    errors: list[ErrorItemOut] = []
    messages: list[MessageItem] = []
    interrupted: bool = False


class RetrieveResponse(BaseModel):
    """检索响应"""
    thread_id: str
    query: str
    answer: str
    messages: list[MessageItem] = []


class MemoryUpdateRequest(BaseModel):
    """长期记忆更新请求"""
    user_id: str
    key: str
    value: dict
