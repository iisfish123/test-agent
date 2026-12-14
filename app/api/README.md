# Agent API Server

基于 FastAPI 的 Agent 服务端，提供 SSE 流式接口。

## 启动服务

确保已在根目录完成 `pnpm install`。

```bash
uv run main.py
```

## 接口说明

### `POST /api/chat`

**请求体:**
```json
{
  "message": "用户的问题",
  "thread_id": "可选的会话ID"
}
```

**响应:**
`text/event-stream` (SSE)
- `agent_start`: 任务开始
- `llm_start`: LLM 开始思考
- `tool_start`: 工具开始执行
- `tool_end`: 工具执行完成
- `agent_end`: 最终回答生成
- `error`: 执行错误
