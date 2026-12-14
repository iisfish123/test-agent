# Agent Execution Engine

这是项目的核心 Python 执行引擎，负责 Agent 的逻辑驱动和工具执行。

## 目录说明

- `src/agent`: Agent 核心逻辑、中间件协议及持久化实现。
- `src/tools`: 工具注册中心，包含搜索、文件操作等工具。
- `src/llm`: 大模型调用客户端。
- `src/filesystem`: 文件系统操作封装。

## 运行与测试

### 运行 CLI 交互
```bash
uv run python main.py
```

### 运行单元测试
```bash
uv run pytest
```

## 依赖管理

本项目使用 `uv` 进行依赖管理。若需添加新依赖，请运行：
```bash
uv add <package_name>
```
