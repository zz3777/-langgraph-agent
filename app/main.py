"""FastAPI 应用入口"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from app.api.routes import router
from app.models.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时检查 DeepSeek API Key 是否配置"""
    if not settings.deepseek_api_key:
        print("⚠️  WARNING: DEEPSEEK_API_KEY 未设置。请在环境变量或 settings 中配置。")
    yield


app = FastAPI(
    title="稿件审校Agent系统",
    description="基于 LangGraph 的稿件审校（三校三审）与资料检索系统",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS：允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 路由
app.include_router(router)

# 静态文件（前端）
static_dir = Path(__file__).resolve().parent.parent / "static"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")


@app.get("/")
async def root():
    return RedirectResponse(url="/index.html")


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
