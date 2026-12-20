# Spec: 产品数据根（`~/.test-agent`）设计

日期：2026-12-19
状态：待评审

> 参考文档：`docs/数据根.md`（Trae 目录实现的完整记录）。
> 本文档定义 **test-agent 自身**的数据根结构、首期落地范围与 TODO 清单。

---

## 1. 背景

桌面端（Electron + Vue3）目前存在两个问题：

1. **聊天记录存在浏览器 localStorage**（`localStorage['test-agent:sessions']`），
   随渲染进程清理而丢失，且对 agent 端不可见，无法作为长期记忆来源。
2. **没有产品级数据根**。缓存、配置、记忆等无处安放，散落各处。

Trae 的方案（见 `docs/数据根.md`）是**双目录并存**：运行时层交给 Electron 默认
`userData`，产品领域数据另起 `~/.trae/`。test-agent 全盘采用该方案。

---

## 2. 关键决策（已与用户确认）

| 决策点 | 结论 |
| --- | --- |
| 双目录方案 | ✅ 采纳。保留 Electron 默认 `userData` 作为运行时根，新增 `~/.test-agent/` 作为产品领域根 |
| 创建时机 | 惰性创建（首次用到才建），不在安装时铺满 |
| 首期 memory | 仅 `memory/user_profile.md`（用户画像） |
| `memory/project_memory.md` | TODO，首期不做 |
| 会话记录存放 | 从 localStorage 迁移到 `sessions/<sessionId>/`（会话级对话记录） |
| `user_profile.md` 读写的唯一主体 | **全程由 agent 作为工具进行读写**（不由前端直接改） |
| `config` / `permission` / `user_rules` / `log` / `cache/preview` | 记录在文档，作为 **TODO** |
| 目录实现 | 全抄 Trae（结构与命名尽量对齐，便于迁移与心智一致） |

---

## 3. 目标目录结构

```text
~/.test-agent/                              # 产品领域根（点目录，家目录下）
├── memory/
│   └── user_profile.md                     # 【首期】用户画像，由 agent 工具读写
│   # TODO:
│   #   memory/projects/<编码路径>-p2-<hash>/project_memory.md
│   #   memory/projects/<编码路径>-p2-<hash>/<yyyyMMdd>/{topics.md, session_memory_<id>.jsonl}
├── sessions/
│   └── <sessionId>/                         # 【首期】会话级对话记录（替代 localStorage）
│       ├── meta.json                        # 会话元数据（标题、创建/更新时间、cwd 等）
│       └── messages.jsonl                   # 追加写的消息流（role/content/事件）
├── config/                                  # TODO：产品配置
├── permission/                              # TODO：permission/global.json
├── user_rules/                              # TODO：user_rules/rule-<ts>.md
├── log/                                     # TODO：产品日志
└── cache/
    └── preview/                             # TODO：文件预览缓存（LRU + 孤儿清理）
```

### 3.1 与运行时根的关系

- 运行时根仍为 Electron 默认 `userData`（macOS：`~/Library/Application Support/<AppName>/`），
  Cache / GPU / Cookies / IndexedDB / Local Storage 等交给 Electron 自动管理，**test-agent 不自行实现**。
- 产品领域根 `~/.test-agent/` 由主进程在 `app.whenReady()` 之前用常量声明，
  各子目录在**首次使用时惰性创建**（`fs.mkdir(..., { recursive: true })`）。
- 因此**不**调用 `app.setPath('userData', ...)` 把运行时根搬走 —— 保持与 Trae 一致的双目录。

---

## 4. 首期落地范围

### 4.1 `memory/user_profile.md` —— 用户画像

- **唯一读写主体是 agent 工具**。前端/引擎不直接写该文件；渲染层不暴露写接口。
- 工具形态（建议）：
  - `read_user_profile()` → 返回画像文本（不存在则返回空）。
  - `write_user_profile(content)` → 覆盖写入（或结构化 upsert）。
- **注入时机**：Agent 初始化时读取 `~/.test-agent/memory/user_profile.md`，
  与 `user_rules` 一并拼进 system prompt（对齐 Trae 的「读 → 用 → 写回」闭环）。
- 文件不存在时不报错，返回空画像。

### 4.2 `sessions/<sessionId>/` —— 会话级对话记录

- 取代当前前端 `localStorage['test-agent:sessions']`。
- 由**主进程**负责落盘（渲染层经 preload 暴露的 IPC 调用），保证数据在用户磁盘而非浏览器存储。
- 文件布局（首期建议）：
  - `meta.json`：`{ id, title, createdAt, updatedAt, cwd }`
  - `messages.jsonl`：每行一条消息/事件（append-only），便于增量写入与流式追加。
- 会话列表 = 扫描 `sessions/*/meta.json` 汇总。

### 4.3 目录初始化

- 主进程启动时**只创建所需目录的最小集合**（首期：`memory/`、`sessions/`），
  其余 TODO 目录在对应功能落地时再惰性创建。

---

## 5. TODO 清单（记录在案，首期不实现）

| 目录 | 用途 | 归属 |
| --- | --- | --- |
| `memory/projects/<...>/project_memory.md` | 项目级规则/约束/约定/经验 | 引擎 + agent 工具 |
| `memory/projects/<...>/<yyyyMMdd>/topics.md` | 当天话题级摘要 | 引擎 |
| `memory/projects/<...>/<yyyyMMdd>/session_memory_*.jsonl` | 按天归档的会话记忆 | 引擎 |
| `config/` | 产品配置（模型、工作目录默认值等） | 主进程 |
| `permission/global.json` | 权限/沙箱配置 | 主进程 |
| `user_rules/rule-<ts>.md` | 用户自定义规则，拼进 `<user_rules>` | 引擎 |
| `log/` | 产品日志 | 主进程 |
| `cache/preview/` | 文件预览缓存（key = `sha1(源路径)+handlerId+handlerVersion`，源 `mtime+size` 判定复用，LRU + 孤儿清理） | 主进程（见文件预览 Spec） |

> 文件预览子系统的完整设计（LibreOffice 探测、点击聊天框文件开新窗口、处理器协议等）另立 Spec。

---

## 6. 验收标准

1. 首次启动后，`~/.test-agent/` 惰性生成 `memory/`、`sessions/` 两个目录，其余不生成。
2. agent 工具可读写 `memory/user_profile.md`；重启后画像仍可被读取并注入 system prompt。
3. 会话消息不再写入 localStorage，而是落到 `sessions/<sessionId>/messages.jsonl`；
   重启桌面端后会话列表与消息可恢复。
4. `userData`（运行时根）路径保持不变，未被搬迁。

---

## 7. 不在本次范围（YAGNI）

- 不实现第 5 节的任何 TODO 目录。
- 不引入插件/技能/设计库生态（`builtin/`、`extensions/`、`design_libraries/`）。
- 不做数据根的多设备同步、加密与迁移工具。
