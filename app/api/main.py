import json
import asyncio
import logging
from typing import Optional, Any
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 从 app.engine 导入 Agent 核心
import sys
import os
# 将 app/engine/src 加入 path，支持直接导入 agent, tools 等
engine_src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine", "src")
if engine_src not in sys.path:
    sys.path.append(engine_src)

from agent.agent import Agent, AgentEvent
from tools.registry import TOOLS
from tools.wrapper import FunctionTool

# 初始化日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Agent API Server")

# 允许跨域，方便开发调试
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str
    thread_id: str = "default"

# 组装工具
agent_tools = [
    FunctionTool(
        func=t["function"],
        name=name,
        description=t["description"],
        parameters=t["parameters"]
    )
    for name, t in TOOLS.items()
]

@app.post("/api/chat")
async def chat(request: ChatRequest):
    async def event_generator():
        # 实例化 Agent
        agent = Agent(tools=agent_tools, thread_id=request.thread_id)
        
        # 事件队列
        queue = asyncio.Queue()

        # 定义回调
        async def on_agent_event(event: AgentEvent, data: Any):
            await queue.put({
                "event": event.value,
                "data": data
            })

        # 在后台运行 Agent
        task = asyncio.create_task(agent.invoke(request.message, on_event=on_agent_event))

        while not task.done() or not queue.empty():
            try:
                # 等待事件，带超时以防止阻塞
                event_data = await asyncio.wait_for(queue.get(), timeout=0.1)
                yield {
                    "event": event_data["event"],
                    "data": json.dumps(event_data["data"], ensure_ascii=False)
                }
                queue.task_done()
            except asyncio.TimeoutError:
                if task.done() and queue.empty():
                    break
                continue

        # 检查是否发生错误
        if task.exception():
            err_msg = str(task.exception())
            logger.error(f"Agent execution failed: {err_msg}")
            yield {
                "event": "error",
                "data": json.dumps({"message": err_msg}, ensure_ascii=False)
            }

    return EventSourceResponse(event_generator())

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
