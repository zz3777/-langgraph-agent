# 稿件审校Agent系统

基于 LangGraph 的多 Agent 稿件审校系统，采用"三校三审"流程对稿件进行自动化审校，并支持资料检索功能。后端使用 DeepSeek 大模型驱动各审校 Agent。

## 系统架构

Supervisor（调度器）→ Worker 节点 → Supervisor（闭环），直到 FINISH 结束。

可用 Agent：
- setup_agent — 初始化稿件
- precheck_agent — 预检查
- general_check_agent — 一校：错别字、语法、标点
- format_agent — 格式检查
- professional_check_agent — 二校：参考文献、术语、法规
- full_check_agent — 三校：知识性错误、事实核查、一致性
- quality_gate_agent — 质量门禁评估
- retrieval_agent — 资料检索

## 功能特性

- 三校三审：一校（通用错误）→ 二校（专业规范）→ 三校（知识性与一致性）
- 质量门禁：每校完成后综合评估，按阈值判定是否通过
- 多轮审校：可配置最大校次（1-5轮）
- 长文本支持：自动分块 + 滑动窗口处理超长稿件
- 资料检索：支持内部知识库和网络检索
- 会话持久化：SQLite 存储检查点和审校历史，支持中断恢复
- Web 界面：内置可视化操作页面（审校/检索/恢复会话）

## 快速开始

### 环境要求

Python 3.10+，推荐使用 conda 或 venv 虚拟环境。

### 安装

```bash
git clone https://github.com/zz3777/-langgraph-agent.git
cd -langgraph-agent

conda create -n read python=3.10
conda activate read

pip install -r requirements.txt
```

### 配置

```bash
cp .env.example .env
```

编辑 .env 文件：

```ini
DEEPSEEK_API_KEY=sk-your-api-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
```

### 启动服务

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

或：

```bash
python app/main.py
```

启动后访问：
- Web 界面：http://127.0.0.1:8000
- API 文档：http://127.0.0.1:8000/docs
- ReDoc：http://127.0.0.1:8000/redoc

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/v1/review | 启动稿件审校 |
| POST | /api/v1/retrieve | 启动资料检索 |
| POST | /api/v1/resume | 恢复中断的会话 |
| POST | /api/v1/memory/set | 设置用户长期记忆 |
| GET | /api/v1/memory/{user_id}/{key} | 读取用户记忆 |
| GET | /api/v1/memory/{user_id} | 列出用户所有记忆 |
| GET | /api/v1/health | 健康检查 |

### 审校示例

```bash
curl -X POST http://127.0.0.1:8000/api/v1/review \
  -H "Content-Type: application/json" \
  -d '{"content": "这是一篇测试稿件，企图发现其中的错别字。", "check_level": "full", "max_rounds": 3, "user_id": "test_user"}'
```

### 检索示例

```bash
curl -X POST http://127.0.0.1:8000/api/v1/retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "量子计算的基本原理是什么？", "user_id": "test_user"}'
```

## 项目结构

```
claude-read/
├── app/
│   ├── agents/              # Agent 节点
│   │   ├── supervisor.py    # 调度器（规则 + LLM 混合决策）
│   │   ├── setup_agent.py   # 初始化
│   │   ├── precheck_agent.py
│   │   ├── general_check_agent.py   # 一校
│   │   ├── format_agent.py
│   │   ├── professional_check_agent.py  # 二校
│   │   ├── full_check_agent.py     # 三校
│   │   ├── quality_gate_agent.py   # 质量门禁
│   │   └── retrieval_agent.py      # 检索
│   ├── api/
│   │   ├── routes.py        # FastAPI 路由
│   │   └── schemas.py       # 请求/响应模型
│   ├── core/
│   │   ├── graph.py         # LangGraph 图编译
│   │   ├── llm.py           # LLM 客户端封装
│   │   ├── decorators.py
│   │   ├── document.py      # 文档分块与合并
│   │   ├── message.py       # 消息剪枝
│   │   └── retrieval.py     # 检索实现
│   ├── models/
│   │   ├── state.py         # OverallState 定义
│   │   └── config.py        # 系统配置
│   ├── store/
│   │   ├── sqlite_store.py  # SQLite 记忆存储
│   │   └── file_manager.py
│   └── main.py              # 入口
├── static/                  # 前端
│   ├── index.html
│   ├── style.css
│   └── app.js
├── .env.example
├── requirements.txt
└── README.md
```

## 审校流程

| 校次 | Agent | 检查内容 |
|------|-------|---------|
| 一校 | general_check_agent | 错别字、语法、标点、敏感信息、逻辑序号 |
| 二校 | professional_check_agent | 参考文献格式、专业术语、法规引文 |
| 三校 | full_check_agent | 知识性错误、事实核查、跨章节一致性 |

质量门禁阈值：

| 校次 | 不通过条件 |
|------|-----------|
| 第1校 | 存在 critical 错误 或 major 超过 15 个 |
| 第2校 | 存在 critical 错误 或 critical+major 超过 10 个 |
| 第3校 | 存在 critical 错误 或 major 超过 3 个 |

## 技术栈

- 框架：FastAPI, LangGraph, LangChain
- LLM：DeepSeek（OpenAI 兼容接口）
- 持久化：SQLite（检查点 + 用户记忆）
- 前端：原生 HTML/CSS/JavaScript（无额外依赖）
