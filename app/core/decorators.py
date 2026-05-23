"""Agent 执行装饰器：异常处理、重试、日志"""

import functools
import traceback

from langchain_core.messages import AIMessage


def agent_executor(max_retries: int = 2):
    """Agent 执行包装器：统一异常处理 + 自动重试"""
    def decorator(agent_func):
        @functools.wraps(agent_func)
        def wrapper(state) -> dict:
            agent_name = agent_func.__name__
            retries = state.get("agent_retries", {})
            retries.setdefault(agent_name, 0)

            while retries[agent_name] < max_retries:
                try:
                    result = agent_func(state)
                    retries[agent_name] = 0
                    if "agent_retries" not in result:
                        result["agent_retries"] = retries
                    return result
                except Exception as e:
                    retries[agent_name] += 1
                    tb = traceback.format_exc()
                    if retries[agent_name] >= max_retries:
                        return {
                            "messages": [
                                AIMessage(
                                    content=f"[{agent_name}] 执行失败（已重试{max_retries}次）: {e}"
                                )
                            ],
                            "agent_retries": retries,
                        }
                    # 重试，返回中间消息
                    return {
                        "messages": [
                            AIMessage(
                                content=f"[{agent_name}] 执行出错，第{retries[agent_name]}次重试: {e}"
                            )
                        ],
                        "agent_retries": retries,
                    }
            return {
                "messages": [AIMessage(content=f"[{agent_name}] 达到最大重试次数，跳过")],
                "agent_retries": retries,
            }
        return wrapper
    return decorator
