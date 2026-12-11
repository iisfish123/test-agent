# 模块化 Agent 架构设计 (基于拦截器与持久化)

> **状态：** 待评审
> **日期：** 2026-12-11

## 1. 目标
重构 `Agent` 类，引入严格的协议定义（Protocol），支持异步工具执行、中间件拦截链以及基于 CheckPointer 的状态持久化。

## 2. 核心协议 (Protocols)

### 2.1 Tool 协议 (`src/tools/base.py`)
- **异步支持**：所有工具执行必须是异步的。
- **自描述**：必须提供 `parameters` (JSON Schema)。

```python
from typing import Protocol, Any, Dict, runtime_checkable

@runtime_checkable
class Tool(Protocol):
    name: str
    description: str
    parameters: Dict[str, Any]
    async def __call__(self, **kwargs) -> Any: ...
```

### 2.2 Middleware 协议 (`src/agent/middleware.py`)
- **拦截器模式**：钩子函数接收对象并返回相同类型的对象。
- **生命周期**：覆盖从 Agent 启动到 LLM 调用再到工具执行的全过程。

```python
from typing import Protocol, Any, Dict, List

class Middleware(Protocol):
    def on_agent_start(self, user_input: str) -> str:
        """修改初始用户输入"""
        return user_input

    def handle_llm_request(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """修改发送给 LLM 的消息列表"""
        return messages

    def handle_llm_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """修改 LLM 的返回结果"""
        return response

    def handle_tool_request(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """修改工具调用参数"""
        return args

    def on_agent_end(self, output: str) -> str:
        """修改 Agent 的最终输出"""
        return output
```

### 2.3 CheckPointer 协议 (`src/agent/persistence.py`)
- **线程管理**：通过 `thread_id` 区分不同的对话流。

```python
from typing import Protocol, Any, Dict, Optional

class CheckPointer(Protocol):
    def save(self, thread_id: str, state: Dict[str, Any]) -> None: ...
    def load(self, thread_id: str) -> Optional[Dict[str, Any]]: ...
```

## 3. Agent 核心类设计 (`src/agent/agent.py`)

### 3.1 属性定义
使用 `dataclass` 装饰器，包含所有配置与运行时状态。

```python
@dataclass
class Agent:
    tools: List[Tool]
    model_config: Dict[str, Any]
    middlewares: List[Middleware] = field(default_factory=list)
    checkpointer: Optional[CheckPointer] = None
    
    # 运行时状态
    context: List[Dict[str, Any]] = field(default_factory=list)
    checkPoint: Dict[str, Any] = field(default_factory=dict)
    thread_id: str = field(default="default_thread")
```

### 3.2 执行逻辑 (`invoke` 方法)
1. **初始化/恢复**：若有 `checkpointer`，尝试加载历史状态。
2. **前置拦截**：执行 `on_agent_start`。
3. **主循环**：
   - 拦截请求 -> 调用 LLM (异步) -> 拦截响应。
   - 若有工具调用：拦截参数 -> 异步执行工具 -> 更新状态。
   - **持久化**：每步结束后调用 `checkpointer.save()`。
4. **后置拦截**：执行 `on_agent_end`。

## 4. 目录结构调整
- `src/agent/types.py`: 定义 `Message`, `State` 等共用类型。
- `src/agent/base_middleware.py`: 提供中间件的默认空实现类。
- `src/tools/wrapper.py`: 提供将同步函数转换为 `Tool` 协议的包装器。

## 5. 验收标准
- [ ] `Agent` 类通过 `invoke` 方法能正确处理多轮工具调用。
- [ ] 中间件能成功修改 Prompt 和工具参数。
- [ ] 异步工具执行不阻塞主线程。
- [ ] 模拟进程重启后，能通过 `thread_id` 恢复执行进度。
