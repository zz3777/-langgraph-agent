"""Agent 注册表：所有 Agent 节点统一导出"""

from .setup_agent import setup_agent
from .precheck_agent import precheck_agent
from .general_check_agent import general_check_agent
from .format_agent import format_agent
from .professional_check_agent import professional_check_agent
from .full_check_agent import full_check_agent
from .quality_gate_agent import quality_gate_agent
from .retrieval_agent import retrieval_agent

# Agent 名称到函数的映射（Supervisor 路由用）
AGENT_MAP = {
    "setup_agent": setup_agent,
    "precheck_agent": precheck_agent,
    "general_check_agent": general_check_agent,
    "format_agent": format_agent,
    "professional_check_agent": professional_check_agent,
    "full_check_agent": full_check_agent,
    "quality_gate_agent": quality_gate_agent,
    "retrieval_agent": retrieval_agent,
}

__all__ = [
    "setup_agent", "precheck_agent", "general_check_agent",
    "format_agent", "professional_check_agent", "full_check_agent",
    "quality_gate_agent", "retrieval_agent",
    "AGENT_MAP",
]
