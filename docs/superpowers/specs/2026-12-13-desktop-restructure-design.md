# 桌面端化重构设计（app 引擎 + desktop 桌面端）

日期：2026-12-13
状态：待评审

## 1. 背景与目标

当前仓库 `test-agent` 是单一的 Python uv 项目：`src/` 下是一套基于 Protocol 抽象的 Agent 执行引擎（agent / tools / filesystem / llm / config），`main.py` 是脚本式控制台入口。

后续要引入 **Electron + Vue3** 桌面端，因此需要把仓库拆成两块：

- **app（执行引擎 + 未来 webapi）**：Python，保持 uv 项目形态与现有内部结构。
- **desktop（桌面端）**：Node，electron-vite + Vue3 + TypeScript，pnpm 管理。

交付目标（验收标准）：

1. 现有功能分析文档落盘到 `docs/`（随 docs 一起迁移）。
2. 仓库根目录下存在 `app/engine`（执行引擎入口）、`app/api`（暂空，未来 webapi 入口）、`desktop/**`（桌面端应用入口）。
3. desktop 完成 electron-vite + Vue3 + TS 工程初始化。

## 2. 关键决策（已与用户确认）

| 决策点 | 结论 |
| --- | --- |
| 仓库根组织 | 建 pnpm workspace 编排根（`package.json` + `pnpm-workspace.yaml`，`packages: ["desktop"]`），仅做脚本编排与未来扩展，不含业务依赖 |
| Python 边界 | `app/engine` 与 `app/api` 各自独立 uv 项目（各自 `pyproject.toml`） |
| 引擎内部结构 | 与现状完全一致，仅整体平移，`src/` 目录名不变 |
| 桌面端脚手架 | electron-vite（`@quick-start/electron`）+ Vue3 + TypeScript |
| CLI 入口 | `main.py` 迁移进 `app/engine` 并保留控制台 `while` 交互循环 |
| 文档位置 | `docs/` 整体移入 `app/engine/docs/` |

## 3. 目标目录结构

```text
test-agent/                        # 仓库根（Python + Node 混合仓库）
├── package.json                   # 根：pnpm，private，仅编排脚本，无业务依赖
├── pnpm-workspace.yaml            # packages: ["desktop"]
├── .gitignore                     # 统一忽略 node_modules / .venv / .env / dist 等
├── README.md                      # 仓库总览（引擎 + 桌面端）
├── app/
│   ├── engine/                    # uv python 项目：执行引擎（内部结构不变）
│   │   ├── pyproject.toml
│   │   ├── uv.lock
│   │   ├── .python-version
│   │   ├── main.py                # CLI 入口（保留 while 交互循环）
│   │   ├── .env                   # 从仓库根迁移（gitignored）
│   │   ├── src/
│   │   │   ├── agent/  config/  executor/  filesystem/  llm/  tools/
│   │   │   └── __init__.py
│   │   ├── tests/
│   │   └── docs/                  # 由仓库根 docs/ 迁移而来
│   │       ├── project-analysis.md      # 【新】现有功能分析
│   │       └── superpowers/{plans,specs}/
│   └── api/                       # 未来 webapi（暂空）
│       └── .gitkeep
└── desktop/                       # electron-vite + vue3 + ts
    ├── package.json
    ├── electron.vite.config.ts
    ├── tsconfig*.json
    └── src/{main,preload,renderer}/
```

## 4. 迁移映射（使用 `git mv` 保留历史）

| 原路径 | 新路径 |
| --- | --- |
| `pyproject.toml` | `app/engine/pyproject.toml` |
| `uv.lock` | `app/engine/uv.lock` |
| `.python-version` | `app/engine/.python-version` |
| `main.py` | `app/engine/main.py` |
| `src/**` | `app/engine/src/**` |
| `tests/**` | `app/engine/tests/**` |
| `docs/**` | `app/engine/docs/**` |
| `.env`（本地，gitignored） | `app/engine/.env` |

## 5. 代码影响评估

- `config.py` 用 `Path(__file__).resolve().parent.parent.parent` 定位仓库根 `.env`。迁移后该表达式自然指向 `app/engine/`，与 `.env` 新位置一致，**无需改代码**。
- `main.py` 通过 `sys.path.append(自身目录)` + `from src.*` 导入。迁移后 `自身目录` = `app/engine/`，`src/` 相对其存在，**无需改代码**。
- 测试用 `from src.*` 导入，配合 uv 在 `app/engine` 下运行，**无需改代码**。
- 因此本次为**纯目录平移**，不涉及业务逻辑改动。

## 6. 根编排层内容

- `package.json`：`private: true`，`packageManager` 指向 pnpm，脚本约定：
  - `dev:desktop` → `pnpm --filter desktop dev`
  - `build:desktop` → `pnpm --filter desktop build`
- `pnpm-workspace.yaml`：`packages: ["desktop"]`。
- 根 `.gitignore`：合并 Python 与 Node 忽略项（`.venv/`、`__pycache__/`、`.env`、`node_modules/`、`dist/`、`out/`、`.DS_Store` 等）。

## 7. 桌面端初始化

使用 electron-vite 官方脚手架在 `desktop/` 初始化 Vue3 + TS 工程，随后 `pnpm install`，并纳入 pnpm workspace。默认生成 main / preload / renderer 三进程结构。

## 8. 验证标准

1. `cd app/engine && uv run pytest` 全部通过。
2. `cd app/engine && uv run main.py` 能进入控制台交互循环。
3. `cd desktop && pnpm dev` 能拉起 Electron 窗口。
4. 仓库根存在 `app/engine`、`app/api`、`desktop` 三个入口目录。

## 9. 不在本次范围（YAGNI）

- 不实现 `app/api`（仅建占位空目录）。
- 不实现引擎 ↔ 桌面端之间的 IPC / HTTP 通信协议。
- 不引入引擎的打包与分发（桌面端如何调用本地 Python 引擎）方案。
- 不做引擎内部冗余模块清理（`executor/`、`tools/schemas.py` 等悬空代码保持现状）。
