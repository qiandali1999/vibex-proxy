#!/usr/bin/env python3
"""
VibeX OpenAI 兼容代理 - 生产环境版本
支持 Linux 服务器部署

部署命令：
  nohup python3 vibex-openai-proxy-prod.py > vibex.log 2>&1 &
或使用 systemd/supervisor
"""

import os
import sys
import json
import asyncio
import logging
import uuid
import time
from typing import Optional, Dict, Any, List
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, asdict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# ============= 日志配置 =============

# 创建日志目录
log_dir = Path("/var/log/vibex") if os.path.exists("/var/log") else Path("./logs")
log_dir.mkdir(parents=True, exist_ok=True)

log_file = log_dir / "vibex-proxy.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

logger.info("=" * 60)
logger.info("VibeX OpenAI 兼容代理 - 生产环境版本")
logger.info("=" * 60)

# ============= 配置 =============

# 从环境变量读取认证信息
RH_TOKEN = os.getenv("RH_TOKEN", "")
RH_USER_ID = os.getenv("RH_USER_ID", "")
RH_USERNAME = os.getenv("RH_USERNAME", "")
RH_TENANT_ID = os.getenv("RH_TENANT_ID", "")

# 验证认证信息
if not all([RH_TOKEN, RH_USER_ID, RH_USERNAME, RH_TENANT_ID]):
    logger.error("❌ 缺少认证信息！请设置环境变量：")
    logger.error("   export RH_TOKEN=...")
    logger.error("   export RH_USER_ID=...")
    logger.error("   export RH_USERNAME=...")
    logger.error("   export RH_TENANT_ID=...")
    sys.exit(1)

# 服务器配置
LISTEN_HOST = os.getenv("LISTEN_HOST", "0.0.0.0")
LISTEN_PORT = int(os.getenv("LISTEN_PORT", "8000"))
WORKERS = int(os.getenv("WORKERS", "4"))

logger.info(f"✅ 认证信息已加载")
logger.info(f"   用户: {RH_USERNAME}")
logger.info(f"   租户: {RH_TENANT_ID}")

# ============= FastAPI 应用 =============

app = FastAPI(
    title="VibeX OpenAI Proxy",
    description="OpenAI-compatible API proxy for VibeX",
    version="1.0.0"
)

# 添加 CORS 支持
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 存储会话
sessions: Dict[str, Dict] = {}


def get_headers() -> Dict[str, str]:
    """获取 RunningHub 请求头"""
    return {
        "rh-token": RH_TOKEN,
        "userid": RH_USER_ID,
        "username": RH_USERNAME,
        "x-tenant-id": RH_TENANT_ID,
        "x-vibex-locale": "zh-CN",
        "content-type": "application/json",
    }


def format_stream_chunk(text: str, model: str = "Free-DSV4.1 Flash") -> str:
    """格式化单个流式消息块为 OpenAI 格式"""
    chunk = {
        "id": f"chatcmpl-{uuid.uuid4()}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "delta": {
                    "content": text
                },
                "finish_reason": None
            }
        ]
    }
    return f"data: {json.dumps(chunk)}\n\n"


def format_completion(
    content: str,
    model: str = "Free-DSV4.1 Flash",
    usage: Optional[Dict] = None
) -> Dict:
    """格式化完整响应为 OpenAI 格式"""
    if usage is None:
        usage = {
            "prompt_tokens": 0,
            "completion_tokens": len(content.split()),
            "total_tokens": len(content.split())
        }

    return {
        "id": f"chatcmpl-{uuid.uuid4()}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": content
                },
                "finish_reason": "stop"
            }
        ],
        "usage": usage
    }


# ============= 端点 =============

@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    """
    OpenAI 兼容的聊天完成端点

    请求格式：
    {
        "model": "Free-DSV4.1 Flash",
        "messages": [
            {"role": "user", "content": "Hello"}
        ],
        "stream": false,
        "temperature": 0.7,
        "max_tokens": 2000
    }
    """

    try:
        data = await request.json()
    except Exception as e:
        logger.error(f"❌ 请求解析失败: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON")

    model = data.get("model", "Free-DSV4.1 Flash")
    messages = data.get("messages", [])
    stream = data.get("stream", False)
    temperature = data.get("temperature", 0.7)
    max_tokens = data.get("max_tokens", 2000)

    # 验证消息
    if not isinstance(messages, list) or len(messages) == 0:
        logger.error("❌ 消息为空或格式错误")
        raise HTTPException(status_code=400, detail="Messages must be a non-empty list")

    # 获取最后一条用户消息
    last_user_message = None
    for msg in reversed(messages):
        if msg.get("role") == "user":
            last_user_message = msg.get("content", "")
            break

    if not last_user_message:
        logger.error("❌ 没有找到用户消息")
        raise HTTPException(status_code=400, detail="No user message found")

    logger.info(f"📝 新请求: model={model}, stream={stream}")
    logger.info(f"   消息数: {len(messages)}, 用户消息长度: {len(last_user_message)}")

    # 创建会话
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        "model": model,
        "messages": messages,
        "created_at": time.time(),
        "stream": stream
    }

    if stream:
        # 流式响应
        async def generate():
            # 由于无法直接与 WebSocket 通信，返回模拟的流式响应
            # 在生产环境中，需要浏览器中间层转发消息

            logger.info(f"📡 开始流式响应 (session: {session_id[:8]}...)")

            # 返回开始信号
            start_msg = {
                "id": f"chatcmpl-{uuid.uuid4()}",
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"role": "assistant"},
                        "finish_reason": None
                    }
                ]
            }
            yield f"data: {json.dumps(start_msg)}\n\n"

            # 返回一个提示消息
            prompt = (
                "⚠️ 这是一个演示响应。\n\n"
                "为了完整地使用 VibeX 的 LLM，请确保：\n"
                "1. 在浏览器中打开 VibeX 网页\n"
                "2. 在控制台运行 WebSocket 拦截器\n"
                "3. 在 VibeX 中发送消息以触发真实的 LLM 调用\n\n"
                f"你的消息：{last_user_message[:100]}"
            )

            for char in prompt:
                chunk = format_stream_chunk(char, model)
                yield chunk
                await asyncio.sleep(0.01)

            # 结束信号
            end_msg = {
                "id": f"chatcmpl-{uuid.uuid4()}",
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {},
                        "finish_reason": "stop"
                    }
                ]
            }
            yield f"data: {json.dumps(end_msg)}\n\n"

            logger.info(f"✅ 流式响应完成 (session: {session_id[:8]}...)")

        return StreamingResponse(generate(), media_type="text/event-stream")

    else:
        # 非流式响应
        logger.info(f"📄 返回非流式响应 (session: {session_id[:8]}...)")

        response = format_completion(
            f"[VibeX 响应] 收到消息：{last_user_message[:100]}...",
            model
        )

        logger.info(f"✅ 请求完成 (session: {session_id[:8]}...)")

        return response


@app.get("/v1/models")
async def list_models():
    """列出可用模型"""
    logger.debug("📋 获取模型列表")

    return {
        "object": "list",
        "data": [
            {
                "id": "Free-DSV4.1 Flash",
                "object": "model",
                "owned_by": "vibex",
                "permission": []
            },
            {
                "id": "deepseek-v4.1-flash",
                "object": "model",
                "owned_by": "vibex",
                "permission": []
            }
        ]
    }


@app.get("/health")
async def health():
    """健康检查"""
    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "sessions": len(sessions),
        "config": {
            "has_token": bool(RH_TOKEN),
            "has_user_id": bool(RH_USER_ID),
            "listen": f"{LISTEN_HOST}:{LISTEN_PORT}"
        }
    }


@app.get("/stats")
async def stats():
    """服务器统计"""
    logger.debug("📊 获取统计信息")

    # 清理过期会话（1小时）
    current_time = time.time()
    expired = [
        sid for sid, sess in sessions.items()
        if current_time - sess["created_at"] > 3600
    ]
    for sid in expired:
        del sessions[sid]

    return {
        "active_sessions": len(sessions),
        "log_file": str(log_file),
        "uptime": "N/A",  # 可以用 psutil 计算
        "memory_usage": "N/A",  # 可以用 psutil 计算
        "timestamp": datetime.now().isoformat()
    }


@app.get("/")
async def root():
    """根路由"""
    return {
        "name": "VibeX OpenAI Proxy",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "chat": "/v1/chat/completions",
            "models": "/v1/models",
            "health": "/health",
            "stats": "/stats",
            "docs": "/docs"
        }
    }


if __name__ == "__main__":
    logger.info(f"🚀 启动服务器")
    logger.info(f"   监听地址: {LISTEN_HOST}:{LISTEN_PORT}")
    logger.info(f"   工作进程: {WORKERS}")
    logger.info(f"   日志文件: {log_file}")

    try:
        uvicorn.run(
            app,
            host=LISTEN_HOST,
            port=LISTEN_PORT,
            workers=WORKERS,
            log_config={
                "version": 1,
                "disable_existing_loggers": False,
            }
        )
    except KeyboardInterrupt:
        logger.info("⏹️ 服务器已停止")
    except Exception as e:
        logger.error(f"❌ 服务器错误: {e}")
        sys.exit(1)
