"""消息剪枝工具：避免 State 中的 messages 无限膨胀"""

from langchain_core.messages import BaseMessage, SystemMessage, AIMessage


def estimate_tokens(messages: list[BaseMessage]) -> int:
    """估算消息列表的 token 数（粗略：中文字符*2 + 英文单词*1.3）"""
    total = 0
    for msg in messages:
        content = msg.content if isinstance(msg.content, str) else str(msg.content)
        # 粗略估算
        chinese_chars = sum(1 for c in content if '一' <= c <= '鿿')
        ascii_words = len([w for w in content.split() if all(ord(c) < 128 for c in w)])
        total += chinese_chars * 2 + ascii_words * 1.3
    return int(total)


def prune_messages(
    messages: list[BaseMessage],
    max_tokens: int = 6000,
    keep_recent: int = 4,
) -> list[BaseMessage]:
    """当消息超出 max_tokens 时，保留系统消息 + 最近 keep_recent 轮交互"""
    if estimate_tokens(messages) <= max_tokens:
        return messages

    # 提取系统消息（若有）
    system_msgs = [m for m in messages if isinstance(m, SystemMessage)]
    non_system = [m for m in messages if not isinstance(m, SystemMessage)]

    # 保留最近 keep_recent 条非系统消息
    recent = non_system[-keep_recent:] if len(non_system) > keep_recent else non_system

    # 中间部分压缩为一条摘要
    pruned_count = len(non_system) - len(recent)
    result = list(system_msgs)
    if pruned_count > 0:
        result.append(AIMessage(content=f"[已压缩 {pruned_count} 条历史记录]"))
    result.extend(recent)
    return result
