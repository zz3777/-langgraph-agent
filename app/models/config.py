"""系统配置：DeepSeek 模型参数、路径等"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

# 加载 .env 文件（如果存在）
load_dotenv()


@dataclass
class Settings:
    # DeepSeek 配置
    deepseek_api_key: str = field(
        default_factory=lambda: os.getenv("DEEPSEEK_API_KEY", "")
    )
    deepseek_base_url: str = field(
        default_factory=lambda: os.getenv(
            "DEEPSEEK_BASE_URL",
            "https://api.deepseek.com/v1"
        )
    )
    # 审校用模型（更强的推理能力）
    review_model: str = "deepseek-chat"
    # 检索/简单任务用模型（更快更便宜）
    light_model: str = "deepseek-chat"

    # 路径
    base_dir: str = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    manuscripts_dir: str = field(init=False)
    processed_dir: str = field(init=False)
    reports_dir: str = field(init=False)
    checkpoint_db: str = field(init=False)
    memory_db: str = field(init=False)

    def __post_init__(self):
        self.manuscripts_dir = os.path.join(self.base_dir, "files", "manuscripts")
        self.processed_dir = os.path.join(self.base_dir, "files", "processed")
        self.reports_dir = os.path.join(self.base_dir, "files", "reports")
        self.checkpoint_db = os.path.join(self.base_dir, "checkpoints.db")
        self.memory_db = os.path.join(self.base_dir, "memory.db")
        # 确保目录存在
        for d in [self.manuscripts_dir, self.processed_dir, self.reports_dir]:
            os.makedirs(d, exist_ok=True)


settings = Settings()
