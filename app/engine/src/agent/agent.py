import json
from typing import List, Dict, Optional, Any, Callable, Awaitable
from dataclasses import dataclass, field
import enum
from agent.types import Message, AgentState
from agent.middleware import Middleware
from agent.persistence import CheckPointer
from tools.base import Tool
from llm.client import call_model_async
from memory.user_profile import UserProfileStore, compose_system_prompt

class AgentEvent(str, enum.Enum):
    START = "agent_start"
    LLM_START = "llm_start"
    TOOL_START = "tool_start"
    TOOL_END = "tool_end"
    AGENT_END = "agent_end"
    ERROR = "error"

@dataclass
class Agent:
    """ 智能助手类，支持异步调用、拦截器链和持久化能力 """
    tools: List[Tool] = field(default_factory=list)
    middlewares: List[Middleware] = field(default_factory=list)
    checkpointer: Optional[CheckPointer] = None
    thread_id: str = "default"
    system_prompt: str = "你是一个智能助手，遇到无法直接回答的问题时，可以使用搜索工具查询相关信息，帮助用户解决问题。"
    max_steps: int = 10
    context: List[Dict[str, Any]] = field(default_factory=list)
    checkPoint: Dict[str, Any] = field(default_factory=dict)

    def build_schemas(self) -> List[Dict[str, Any]]:
        """构建工具的 JSON Schema 列表"""
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters
                }
            }
            for t in self.tools
        ]

    def effective_system_prompt(self) -> str:
        """在当前 system prompt 基础上拼接用户长期画像。"""
        profile = UserProfileStore().read()
        return compose_system_prompt(self.system_prompt, profile)

    async def invoke(
        self, 
        user_input: str, 
        on_event: Optional[Callable[[AgentEvent, Any], Awaitable[None]]] = None
    ) -> str:
        """
        异步调用 Agent 解决用户问题。

        Args:
            user_input: 用户输入的查询字符串
            on_event: 事件回调函数

        Returns:
            str: Agent 的最终响应内容
        """
        async def emit(event: AgentEvent, data: Any = None):
            if on_event:
                await on_event(event, data)

        await emit(AgentEvent.START, {"user_input": user_input})

        # 1. 恢复状态
        if self.checkpointer:
            state = self.checkpointer.load(self.thread_id)
            if state:
                self.context = state.get("context", [])
                self.checkPoint = state.get("checkPoint", {})

        # 初始化 context 如果为空
        if not self.context:
            self.context.append({"role": "system", "content": self.effective_system_prompt()})

        # 2. 添加用户输入
        self.context.append({"role": "user", "content": user_input})

        while True:
            # 3. 直接调用模型
            await emit(AgentEvent.LLM_START)
            ai_msg = await call_model_async(self.context, self.build_schemas())
            
            self.context.append(ai_msg)

            # 检查是否有工具调用
            tool_calls = ai_msg.get("tool_calls")
            
            # 持久化（确保对话历史被保存）
            if self.checkpointer:
                self.checkpointer.save(
                    self.thread_id, 
                    {"context": self.context, "checkPoint": self.checkPoint}
                )

            if not tool_calls:
                final_answer = ai_msg.get("content") or ""
                await emit(AgentEvent.AGENT_END, {"content": final_answer})
                return final_answer

            # 4. 执行工具调用
            for tool_call in tool_calls:
                t_name = tool_call["function"]["name"]
                t_args_str = tool_call["function"]["arguments"]
                t_args = json.loads(t_args_str)
                
                await emit(AgentEvent.TOOL_START, {"tool_name": t_name, "arguments": t_args})
                
                # 查找并执行工具
                try:
                    tool = next((t for t in self.tools if t.name == t_name), None)
                    if not tool:
                        result = {"error": f"Tool {t_name} not found"}
                    else:
                        result = await tool(**t_args)
                except Exception as e:
                    result = {"error": str(e)}
                
                await emit(AgentEvent.TOOL_END, {"tool_name": t_name, "output": result})
                
                self.context.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": json.dumps(result, ensure_ascii=False)
                })
