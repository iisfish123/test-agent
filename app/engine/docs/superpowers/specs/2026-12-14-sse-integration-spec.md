# Spec: 基于 SSE 的 Agent 桌面端流式集成方案

## 1. 背景
为了提升桌面端（Electron + Vue3）的交互体验，Agent 的执行过程需要通过 `app/api` 实时推送到前端。本 Spec 定义了如何通过 SSE (Server-Sent Events) 实现这一目标。

## 2. 引擎层改造 (`app/engine`)

### 2.1 事件协议
定义 Agent 执行过程中触发的事件类型。

```python
class AgentEvent:
    START = "agent_start"
    THINKING = "llm_start"
    TOOL_START = "tool_start"
    TOOL_END = "tool_end"
    FINAL_ANSWER = "agent_end"
    ERROR = "error"
```

### 2.2 回调机制
在 `Agent.invoke` 中增加可选的 `on_event` 回调参数：
`async def invoke(self, user_input: str, on_event: Optional[Callable[[str, Any], Awaitable[None]]] = None) -> str`

## 3. API 层实现 (`app/api`)

### 3.1 技术栈
- **FastAPI**: 用于构建 Web 服务。
- **SSE-Starlette**: 用于处理 SSE 流。

### 3.2 接口定义
`POST /api/chat`
- **请求体**: `{"message": str, "thread_id": str}`
- **响应**: `text/event-stream`

### 3.3 数据流向
1. 客户端发起 `POST /api/chat`。
2. API 层实例化 `Agent` 并调用 `invoke`。
3. `invoke` 过程中触发 `on_event`。
4. `on_event` 将事件包装为 SSE 格式推送到客户端。

## 4. 桌面端接入 (`desktop`)

### 4.1 核心组件
- **Renderer (Vue3)**: 使用 `fetch` 读取流式响应，并解析 NDJSON。
- **State (Pinia)**: 管理对话列表及当前步骤的实时状态。

### 4.2 交互表现
- 用户输入问题。
- 界面显示“思考中...”。
- 当 Agent 调用工具时，界面显示“正在调用 [工具名]...”。
- 工具返回后，界面显示“工具执行完成”。
- 最终结果流式渲染。

## 5. 验收标准
1. `app/api` 能够启动并正确引用 `app/engine`。
2. 发起请求后，浏览器/客户端能接收到一系列 SSE 事件。
3. 桌面端界面能根据事件实时更新 UI 状态。
