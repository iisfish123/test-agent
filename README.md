# test-agent

这是一个 Agent 桌面端实验仓库，当前拆分为两块：

- `app/engine`：Python uv 项目，负责 Agent 执行引擎、工具调用、文件系统能力和控制台调试入口。
- `desktop`：Electron + Vue3 + Vite + TypeScript 桌面端应用。

`app/api` 暂时为空目录，后续用于承载 Web API 入口。

## 运行引擎

```bash
pnpm test:engine
pnpm dev:engine
```

也可以直接进入引擎目录运行：

```bash
cd app/engine
uv run pytest
uv run python main.py
```

## 运行桌面端

```bash
pnpm install
pnpm dev:desktop
```
