# test-agent 执行引擎现有功能分析

## 项目定位

当前 `app/engine` 是一个 Python uv 项目，定位为 Agent 执行引擎。它负责：

- 维护对话上下文。
- 调用 DeepSeek Chat Completions API。
- 将本地函数包装为模型可调用的 Tool。
- 执行模型返回的 `tool_calls`。
- 提供文件系统、联网搜索、模拟用户查询等工具能力。
- 通过控制台 `main.py` 提供本地交互式调试入口。

后续仓库会在同一根目录下引入 `desktop/` Electron + Vue3 桌面端，以及 `app/api/` Web API 入口。`app/engine` 保持独立 uv 项目，不直接耦合桌面端实现。

## 当前目录职责

```text
app/engine/
├── main.py                  # 控制台交互入口
├── pyproject.toml           # uv 项目配置
├── src/
│   ├── agent/               # Agent 主循环、状态类型、中间件和持久化协议
│   ├── config/              # .env 配置加载和校验
│   ├── executor/            # 遗留工具执行器
│   ├── filesystem/          # 文件系统协议和本地实现
│   ├── llm/                 # DeepSeek LLM 客户端
│   └── tools/               # Tool 协议、包装器、注册表和 schema 辅助
└── tests/                   # Agent 和文件系统工具测试
```

## 运行时链路

1. `main.py` 加载 `.env`，把 `app/engine` 加入 `sys.path`。
2. `main.py` 遍历 `src.tools.registry.TOOLS`，使用 `FunctionTool` 包装同步或异步函数。
3. `main.py` 实例化 `Agent(tools=agent_tools)`。
4. 控制台 `while True` 持续读取用户输入。
5. `Agent.invoke()` 将用户消息追加到 `context`。
6. `Agent.build_schemas()` 根据工具列表生成模型可识别的 tool schema。
7. `call_model_async()` 调用 DeepSeek Chat Completions API。
8. 如果模型返回 `tool_calls`，Agent 查找对应 Tool 并执行，再把工具结果追加回 `context`。
9. Agent 继续调用模型，直到模型不再返回工具调用并给出最终回答。

## 已实现工具

| 工具名 | 功能 | 关键参数 |
| --- | --- | --- |
| `get_user` | 返回模拟用户信息 | `user_id` |
| `web_search` | 调用 DeepSeek Search API 联网搜索 | `query`, `count` |
| `list_dir` | 列出目录直接子项 | `path` 绝对路径 |
| `glob_files` | 使用 glob 查找文件 | `pattern` 绝对路径 glob |
| `grep_text` | 在文件或目录中正则搜索文本 | `pattern`, `path` |
| `read_file` | 读取 UTF-8 文本文件 | `path` |
| `write_file` | 覆盖写入文本文件，自动创建父目录 | `path`, `content` |
| `edit_file` | 用文本替换方式编辑文件 | `path`, `old_text`, `new_text`, `replace_all` |

## 测试覆盖

- `tests/test_agent_modular.py`
  - 覆盖 Agent 工具调用主流程。
  - 覆盖 CheckPointer 恢复上下文。
- `tests/test_filesystem_tools.py`
  - 覆盖文件读写、编辑、目录列举、glob、grep。
  - 覆盖文件系统工具注册和 `FunctionTool` 异步调用包装。
  - 覆盖文件系统工具必须使用绝对路径的约束。

## 当前已知问题

- `main.py` 是控制台入口，不适合作为 UI 或 API 直接复用。
- `src/tools/registry.py` 同时负责工具实现、工具注册和全局 `LocalFileSystem` 实例装配，后续可以继续拆分。
- `src/executor/tool_executor.py` 与当前 Agent 主循环存在功能重叠，目前属于遗留模块。
- `src/tools/schemas.py` 与 `Agent.build_schemas()` 功能重叠。
- `src/agent/middleware.py` 定义了中间件协议，但当前 Agent 已按需求去掉中间件调用。
- `llm/client.py` 中模型名称、thinking 参数仍然硬编码。
- 文件系统工具当前只要求绝对路径，尚未实现 workspace 沙箱。

## 拆分后的定位

- `app/engine`：Python Agent 执行引擎，继续保留 CLI 调试入口。
- `app/api`：未来 Web API 入口，当前只保留空目录占位。
- `desktop`：Electron + Vue3 + Vite 桌面端入口，后续通过 IPC、HTTP 或子进程方式接入 `app/engine`。
