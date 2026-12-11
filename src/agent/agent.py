import json
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from .types import Message, AgentState
from .middleware import Middleware
from .persistence import CheckPointer
from ..tools.base import Tool
from ..llm.client import call_model_async

@dataclass
class Agent:
    """ 智能助手类，支持异步调用、拦截器链和持久化能力 """
    tools: List[Tool] = field(default_factory=list)
    middlewares: List[Middleware] = field(default_factory=list)
    checkpointer: Optional[CheckPointer] = None
    thread_id: str = "default"
    system_prompt: str = "You are a helpful assistant."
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

    async def invoke(self, user_input: str) -> str:
        """
        异步调用 Agent 解决用户问题。

        Args:
            user_input: 用户输入的查询字符串

        Returns:
            str: Agent 的最终响应内容
        """
        # 1. 恢复状态
        if self.checkpointer:
            state = self.checkpointer.load(self.thread_id)
            if state:
                self.context = state.get("context", [])
                self.checkPoint = state.get("checkPoint", {})

        # 初始化 context 如果为空
        if not self.context:
            self.context.append({"role": "system", "content": self.system_prompt})

        # 2. Agent Start 拦截
        curr_input = user_input
        for mw in self.middlewares:
            curr_input = mw.on_agent_start(curr_input)

        self.context.append({"role": "user", "content": curr_input})

        while True:
            # 3. LLM Request 拦截
            curr_msgs = self.context
            for mw in self.middlewares:
                curr_msgs = mw.handle_llm_request(curr_msgs)

            # 4. 调用模型
            ai_msg = await call_model_async(curr_msgs, self.build_schemas())
            
            # 5. LLM Response 拦截
            for mw in self.middlewares:
                ai_msg = mw.handle_llm_response(ai_msg)
            
            self.context.append(ai_msg)

            # 检查是否有工具调用
            tool_calls = ai_msg.get("tool_calls")
            if not tool_calls:
                break

            # 6. 执行工具调用
            for tool_call in tool_calls:
                t_name = tool_call["function"]["name"]
                t_args_str = tool_call["function"]["arguments"]
                t_args = json.loads(t_args_str)
                
                # 7. Tool Request 拦截
                for mw in self.middlewares:
                    t_args = mw.handle_tool_request(t_name, t_args)
                
                # 查找并执行工具
                try:
                    tool = next((t for t in self.tools if t.name == t_name), None)
                    if not tool:
                        result = {"error": f"Tool {t_name} not found"}
                    else:
                        result = await tool(**t_args)
                except Exception as e:
                    result = {"error": str(e)}
                
                self.context.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": json.dumps(result, ensure_ascii=False)
                })

            # 8. 持久化状态
            if self.checkpointer:
                self.checkpointer.save(
                    self.thread_id, 
                    {"context": self.context, "checkPoint": self.checkPoint}
                )

        # 9. Agent End 拦截
        final_output = self.context[-1].get("content") or ""
        for mw in self.middlewares:
            final_output = mw.on_agent_end(final_output)
        
        return final_output
