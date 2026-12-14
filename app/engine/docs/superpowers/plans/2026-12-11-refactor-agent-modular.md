# 模块化 Agent 重构实施计划

> **对于 Agent 开发者：** 必须使用子任务驱动开发 (推荐) 或 执行计划 技能按任务逐步实施。步骤使用复选框 (`- [ ]`) 语法进行跟踪。

**目标：** 根据 [2026-12-11-modular-agent-design.md](file:///Users/lkz/练习/test-agent/docs/superpowers/specs/2026-12-11-modular-agent-design.md) 重构 Agent 类，实现异步支持、拦截器链和持久化能力。

**架构设计：** 引入 `Protocol` 定义核心契约，将模型调用、工具执行和状态持久化完全解耦。使用中间件链处理跨切面逻辑。

**技术栈：** Python, `uv`, `httpx` (替代 requests 以支持异步), `python-dotenv`, `pytest-asyncio`

---

### 任务 1：环境准备与基础类型定义

**涉及文件：**
- 修改：`pyproject.toml`
- 新建：`src/agent/types.py`

- [ ] **步骤 1：添加异步依赖**
运行：`uv add httpx pytest-asyncio`
- [ ] **步骤 2：定义共用类型**
文件：`src/agent/types.py`
```python
from typing import Dict, List, Any, TypedDict

class Message(TypedDict):
    role: str
    content: str
    tool_calls: Optional[List[Dict[str, Any]]]
    tool_call_id: Optional[str]

class AgentState(TypedDict):
    context: List[Message]
    checkPoint: Dict[str, Any]
```

---

### 任务 2：定义核心协议 (Protocols)

**涉及文件：**
- 新建：`src/tools/base.py`
- 新建：`src/agent/middleware.py`
- 新建：`src/agent/persistence.py`

- [x] **步骤 1：定义 Tool 协议**
文件：`src/tools/base.py`
```python
from typing import Protocol, Any, Dict, runtime_checkable

@runtime_checkable
class Tool(Protocol):
    name: str
    description: str
    parameters: Dict[str, Any]
    async def __call__(self, **kwargs) -> Any: ...
```
- [x] **步骤 2：定义 Middleware 协议**
文件：`src/agent/middleware.py`
```python
from typing import Protocol, Any, Dict, List

class Middleware(Protocol):
    def on_agent_start(self, user_input: str) -> str: return user_input
    def handle_llm_request(self, messages: List[Dict]) -> List[Dict]: return messages
    def handle_llm_response(self, response: Dict) -> Dict: return response
    def handle_tool_request(self, name: str, args: Dict) -> Dict: return args
    def on_agent_end(self, output: str) -> str: return output
```
- [x] **步骤 3：定义 CheckPointer 协议**
文件：`src/agent/persistence.py`
```python
from typing import Protocol, Any, Dict, Optional

class CheckPointer(Protocol):
    def save(self, thread_id: str, state: Dict[str, Any]) -> None: ...
    def load(self, thread_id: str) -> Optional[Dict[str, Any]]: ...
```

---

### 任务 3：实现工具包装器与异步 LLM 客户端

**涉及文件：**
- 新建：`src/tools/wrapper.py`
- 修改：`src/llm/client.py`

- [ ] **步骤 1：实现同步转异步工具包装器**
文件：`src/tools/wrapper.py`
```python
import asyncio
from typing import Callable, Any, Dict
from .base import Tool

class FunctionTool:
    def __init__(self, func: Callable, name: str, description: str, parameters: Dict):
        self.func = func
        self.name = name
        self.description = description
        self.parameters = parameters

    async def __call__(self, **kwargs) -> Any:
        if asyncio.iscoroutinefunction(self.func):
            return await self.func(**kwargs)
        return await asyncio.to_thread(self.func, **kwargs)
```
- [ ] **步骤 2：重构 LLM 客户端为异步并支持拦截**
文件：`src/llm/client.py`
```python
import httpx
from ..config.config import Config

async def call_model_async(messages: List[Dict], tools_schema: List[Dict]) -> Dict:
    Config.validate()
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{Config.API_BASE}/chat/completions",
            headers={"Authorization": f"Bearer {Config.API_KEY}"},
            json={
                "model": "deepseek-chat",
                "messages": messages,
                "tools": tools_schema,
                "tool_choice": "auto"
            },
            timeout=60.0
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]
```

---

### 任务 4：重构 Agent 类实现拦截器链

**涉及文件：**
- 修改：`src/agent/agent.py`

- [ ] **步骤 1：重写 Agent.invoke 为异步逻辑并集成中间件**
文件：`src/agent/agent.py`
```python
@dataclass
class Agent:
    tools: List[Tool]
    middlewares: List[Middleware] = field(default_factory=list)
    checkpointer: Optional[CheckPointer] = None
    thread_id: str = "default"
    context: List[Dict] = field(default_factory=list)
    checkPoint: Dict = field(default_factory=dict)

    async def invoke(self, user_input: str) -> str:
        # 1. 恢复状态
        if self.checkpointer:
            state = self.checkpointer.load(self.thread_id)
            if state:
                self.context = state.get("context", [])
                self.checkPoint = state.get("checkPoint", {})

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

            if not ai_msg.get("tool_calls"):
                break

            # 6. 工具处理
            for tool_call in ai_msg["tool_calls"]:
                t_name = tool_call["function"]["name"]
                t_args = json.loads(tool_call["function"]["arguments"])
                
                # 7. Tool Request 拦截
                for mw in self.middlewares:
                    t_args = mw.handle_tool_request(t_name, t_args)
                
                # 执行工具
                tool = next(t for t in self.tools if t.name == t_name)
                result = await tool(**t_args)
                
                self.context.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": json.dumps(result, ensure_ascii=False)
                })

            # 8. 持久化
            if self.checkpointer:
                self.checkpointer.save(self.thread_id, {"context": self.context, "checkPoint": self.checkPoint})

        # 9. Agent End 拦截
        final_output = self.context[-1]["content"]
        for mw in self.middlewares:
            final_output = mw.on_agent_end(final_output)
        
        return final_output
```

---

### 任务 5：更新入口文件与验证

**涉及文件：**
- 修改：`main.py`
- 新建：`tests/test_agent_modular.py`

- [ ] **步骤 1：更新 main.py 支持异步运行**
- [ ] **步骤 2：编写测试用例验证中间件拦截能力**
- [ ] **步骤 3：编写测试用例验证 CheckPointer 持久化与恢复**
- [ ] **步骤 4：运行测试并修复问题**
运行：`pytest tests/test_agent_modular.py`
