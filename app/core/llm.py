"""DeepSeek LLM 调用封装"""

from langchain_openai import ChatOpenAI
from app.models.config import settings


def get_deepseek_chat(
    model: str = "",
    temperature: float = 0.1,
    max_tokens: int = 4096,
    streaming: bool = False,
) -> ChatOpenAI:
    """获取 DeepSeek 聊天模型实例"""
    return ChatOpenAI(
        model=model or settings.review_model,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        temperature=temperature,
        max_tokens=max_tokens,
        streaming=streaming,
    )


def get_review_llm(**kwargs):
    """审校用模型（强推理）"""
    return get_deepseek_chat(model=settings.review_model, **kwargs)


def get_light_llm(**kwargs):
    """轻量模型（快速任务）"""
    return get_deepseek_chat(model=settings.light_model, temperature=0.0, **kwargs)
