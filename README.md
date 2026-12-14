# Test-Agent

这是一个高度模块化的智能助手（Agent）实验项目，采用了 **Python 执行引擎 + FastAPI 服务端 + Electron 桌面端** 的现代化架构。

## 项目架构

项目采用 pnpm monorepo 结构进行组织：

- **`app/engine`**: 核心 Python 执行引擎。负责 LLM 调度、工具注册（联网搜索、文件系统操作等）及 Agent 状态持久化。
- **`app/api`**: 基于 FastAPI 的服务端。通过 SSE (Server-Sent Events) 协议为前端提供流式响应。
- **`desktop`**: 基于 Electron + Vue3 + Vite 的桌面端应用。提供极致的交互体验和 Agent 执行过程的可视化展示。

---

## 快速开始

在开始之前，请确保你已经安装了以下工具：
- [pnpm](https://pnpm.io/)
- [uv](https://github.com/astral-sh/uv) (Python 包管理工具)

### 1. 安装依赖

在根目录下运行：
```bash
pnpm install
```

### 2. 配置环境

在 `app/engine` 目录下创建 `.env` 文件，并填入你的 API Key：
```env
DEEPSEEK_API_KEY=your_api_key_here
```

### 3. 启动项目

你需要同时开启两个进程来运行完整的桌面端体验。

#### 步骤 A: 启动 API 服务 (提供引擎支撑)
```bash
# 在根目录运行
pnpm run:api
# 或者进入子目录
cd app/api && uv run main.py
```
*服务将运行在 `http://localhost:8000`*

#### 步骤 B: 启动桌面应用
```bash
# 在根目录运行
pnpm dev:desktop
```

---

## 常用命令汇总

| 命令 | 说明 |
| :--- | :--- |
| `pnpm dev:desktop` | 启动桌面端开发模式 |
| `pnpm run:api` | 启动 FastAPI 服务端 (SSE) |
| `pnpm run:engine` | 在终端直接运行 Python Agent (CLI 模式) |
| `pnpm test:engine` | 运行 Python 引擎单元测试 |
| `pnpm build:desktop` | 构建桌面端安装包 |

---

## 技术亮点

- **流式交互**: 采用 SSE 技术，实时推送 Agent 的思考过程和工具调用状态。
- **持久化能力**: 基于 `thread_id` 的任务进度存储，支持对话中断与恢复。
- **异步驱动**: 全链路异步化处理，支持高并发工具执行。
- **安全沙箱**: 文件系统操作支持基于路径的校验与交互式确认。
