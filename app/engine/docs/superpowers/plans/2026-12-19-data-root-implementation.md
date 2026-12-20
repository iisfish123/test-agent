# 产品数据根（`~/.test-agent`）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 落地 test-agent 的产品数据根 `~/.test-agent/`：首期包含 `memory/user_profile.md`（由 agent 工具读写并注入 system prompt）与 `sessions/<sessionId>/`（会话记录，替代前端 localStorage）。

**Architecture:** 双目录——运行时层继续交给 Electron 默认 `userData`（不改动）；产品领域数据落在 `~/.test-agent/`，惰性创建。引擎侧（Python）新增 `memory` 包承载用户画像的读写与 prompt 组装；桌面端主进程（TS）负责数据根初始化与会话文件的读写，渲染层只经 preload 暴露的 IPC 访问。

**Tech Stack:** Python 3.13 + setuptools + pytest（engine）；Electron 39 + Vue3 + TypeScript + electron-vite + vitest（desktop）。

**Spec:** `app/engine/docs/superpowers/specs/2026-12-19-data-root-design.md`
**参考:** `app/engine/docs/数据根.md`

---

## File Structure

**Created**
- `app/engine/src/memory/__init__.py` —— `memory` 包声明（空文件）。
- `app/engine/src/memory/user_profile.py` —— 数据根路径常量 + `UserProfileStore` + `compose_system_prompt`。
- `app/engine/tests/test_user_profile.py` —— 引擎侧测试。
- `desktop/src/main/dataRoot.ts` —— 桌面端数据根路径 + 惰性初始化。
- `desktop/src/main/dataRoot.test.ts`
- `desktop/src/main/sessionStore.ts` —— 会话 CRUD（`meta.json` + `messages.jsonl`）。
- `desktop/src/main/sessionStore.test.ts`

**Modified**
- `app/engine/pyproject.toml` —— packages 增加 `memory`。
- `app/engine/src/tools/registry.py` —— 注册 `read_user_profile` / `update_user_profile` 工具。
- `app/engine/src/agent/agent.py` —— 注入用户画像到 system prompt。
- `desktop/package.json` —— 增加 `vitest` 依赖与 `test` 脚本。
- `desktop/src/main/index.ts` —— 启动时初始化数据根 + 注册会话 IPC。
- `desktop/src/preload/index.ts` —— 暴露 `window.api.sessions`。
- `desktop/src/renderer/src/env.d.ts` —— 补充类型。
- `desktop/src/renderer/src/App.vue` —— 会话持久化从 localStorage 迁移到 IPC。

---

## Part A：引擎侧长期记忆（Python）

### Task A1: `memory` 包与 `UserProfileStore`

**Files:**
- Create: `app/engine/src/memory/__init__.py`
- Create: `app/engine/src/memory/user_profile.py`
- Modify: `app/engine/pyproject.toml:17`
- Test: `app/engine/tests/test_user_profile.py`

- [ ] **Step 1: 建包并登记到 pyproject**

创建空文件 `app/engine/src/memory/__init__.py`。

修改 `app/engine/pyproject.toml` 第 17 行为：

```toml
packages = ["agent", "tools", "llm", "filesystem", "config", "executor", "memory"]
```

- [ ] **Step 2: 同步环境**

Run: `cd app/engine && uv sync`
Expected: 无报错，editable 安装刷新。

- [ ] **Step 3: 写失败测试**

创建 `app/engine/tests/test_user_profile.py`：

```python
import os
import sys
from pathlib import Path

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from memory.user_profile import UserProfileStore


def test_read_returns_none_when_file_missing(tmp_path: Path):
    store = UserProfileStore(path=tmp_path / "user_profile.md")
    assert store.read() is None


def test_write_then_read_roundtrip(tmp_path: Path):
    store = UserProfileStore(path=tmp_path / "memory" / "user_profile.md")
    result = store.write("# 用户画像\n- 偏好深色主题\n")

    assert result["path"] == str(tmp_path / "memory" / "user_profile.md")
    assert result["bytes_written"] > 0
    assert store.read() == "# 用户画像\n- 偏好深色主题\n"
```

- [ ] **Step 4: 运行测试确认失败**

Run: `cd app/engine && uv run pytest tests/test_user_profile.py -v`
Expected: FAIL —— `ModuleNotFoundError: No module named 'memory.user_profile'`

- [ ] **Step 5: 实现**

创建 `app/engine/src/memory/user_profile.py`：

```python
from pathlib import Path
from typing import Any, Dict, Optional

DATA_ROOT = Path.home() / ".test-agent"
MEMORY_DIR = DATA_ROOT / "memory"
USER_PROFILE_PATH = MEMORY_DIR / "user_profile.md"


class UserProfileStore:
    """用户画像存储：唯一落盘位置为 <DATA_ROOT>/memory/user_profile.md。"""

    def __init__(self, path: Optional[Path] = None) -> None:
        # 运行期解析默认路径，便于测试用 monkeypatch 替换模块常量
        self.path = path if path is not None else USER_PROFILE_PATH

    def read(self) -> Optional[str]:
        if not self.path.exists():
            return None
        return self.path.read_text(encoding="utf-8")

    def write(self, content: str) -> Dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(content, encoding="utf-8")
        return {"path": str(self.path), "bytes_written": len(content.encode("utf-8"))}
```

- [ ] **Step 6: 运行测试确认通过**

Run: `cd app/engine && uv run pytest tests/test_user_profile.py -v`
Expected: PASS（2 passed）

- [ ] **Step 7: 提交**

```bash
git add app/engine/src/memory/__init__.py app/engine/src/memory/user_profile.py app/engine/pyproject.toml app/engine/tests/test_user_profile.py
git commit -m "feat(engine): add memory package with UserProfileStore"
```

---

### Task A2: `compose_system_prompt` 纯函数

**Files:**
- Modify: `app/engine/src/memory/user_profile.py`
- Test: `app/engine/tests/test_user_profile.py`

- [ ] **Step 1: 追加失败测试**

在 `app/engine/tests/test_user_profile.py` 顶部 import 行改为：

```python
from memory.user_profile import UserProfileStore, compose_system_prompt
```

在文件末尾追加：

```python
def test_compose_prompt_without_profile_returns_base():
    assert compose_system_prompt("BASE", None) == "BASE"
    assert compose_system_prompt("BASE", "   ") == "BASE"


def test_compose_prompt_with_profile_appends_section():
    result = compose_system_prompt("BASE", "  偏好简洁  ")
    assert result.startswith("BASE")
    assert "偏好简洁" in result
```

- [ ] **Step 2: 运行确认失败**

Run: `cd app/engine && uv run pytest tests/test_user_profile.py -k compose -v`
Expected: FAIL —— `ImportError: cannot import name 'compose_system_prompt'`

- [ ] **Step 3: 实现**

在 `app/engine/src/memory/user_profile.py` 末尾追加：

```python
PROFILE_HEADER = "## 用户长期画像（来自 ~/.test-agent/memory/user_profile.md）"


def compose_system_prompt(base_prompt: str, profile: Optional[str]) -> str:
    """把用户画像拼接到 system prompt 之后；画像为空时原样返回。"""
    if not profile or not profile.strip():
        return base_prompt
    return f"{base_prompt}\n\n{PROFILE_HEADER}\n{profile.strip()}"
```

- [ ] **Step 4: 运行确认通过**

Run: `cd app/engine && uv run pytest tests/test_user_profile.py -v`
Expected: PASS（4 passed）

- [ ] **Step 5: 提交**

```bash
git add app/engine/src/memory/user_profile.py app/engine/tests/test_user_profile.py
git commit -m "feat(engine): compose system prompt with user profile"
```

---

### Task A3: 注册用户画像工具

**Files:**
- Modify: `app/engine/src/tools/registry.py`
- Test: `app/engine/tests/test_user_profile.py`

- [ ] **Step 1: 追加失败测试**

在 `app/engine/tests/test_user_profile.py` 末尾追加：

```python
from tools.registry import TOOLS


def test_user_profile_tools_are_registered_and_callable(tmp_path: Path, monkeypatch):
    import tools.registry as registry

    monkeypatch.setattr(registry.user_profile, "path", tmp_path / "user_profile.md")

    for name in ["read_user_profile", "update_user_profile"]:
        assert name in TOOLS
        assert "parameters" in TOOLS[name]

    TOOLS["update_user_profile"]["function"](content="画像A")
    assert TOOLS["read_user_profile"]["function"]() == "画像A"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd app/engine && uv run pytest tests/test_user_profile.py -k registered -v`
Expected: FAIL —— `AttributeError: module 'tools.registry' has no attribute 'user_profile'`

- [ ] **Step 3: 实现**

修改 `app/engine/src/tools/registry.py`：在 import 区加入

```python
from memory.user_profile import UserProfileStore
```

在 `filesystem = LocalFileSystem()` 下一行加入

```python
user_profile = UserProfileStore()
```

在 `TOOLS = {` 字典中追加两个条目（放在 `"web_search"` 之后）：

```python
    "read_user_profile": {
        "function": user_profile.read,
        "description": "读取用户长期画像（memory/user_profile.md）。当需要了解用户偏好、背景或历史约定时调用。",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    "update_user_profile": {
        "function": user_profile.write,
        "description": "覆盖写入用户长期画像（memory/user_profile.md）。当用户表达了值得长期记住的偏好/背景/约定时调用，content 为完整的 Markdown 文本。",
        "parameters": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "完整的用户画像 Markdown 内容"
                }
            },
            "required": ["content"]
        }
    },
```

- [ ] **Step 4: 运行确认通过**

Run: `cd app/engine && uv run pytest tests/test_user_profile.py -v`
Expected: PASS（5 passed）

- [ ] **Step 5: 提交**

```bash
git add app/engine/src/tools/registry.py app/engine/tests/test_user_profile.py
git commit -m "feat(engine): register user profile read/write tools"
```

---

### Task A4: Agent 注入用户画像

**Files:**
- Modify: `app/engine/src/agent/agent.py`
- Test: `app/engine/tests/test_user_profile.py`

- [ ] **Step 1: 追加失败测试**

在 `app/engine/tests/test_user_profile.py` 末尾追加：

```python
import pytest

from agent.agent import Agent


def test_effective_system_prompt_without_profile(monkeypatch, tmp_path: Path):
    import memory.user_profile as up

    monkeypatch.setattr(up, "USER_PROFILE_PATH", tmp_path / "missing.md")
    agent = Agent()
    assert agent.effective_system_prompt() == agent.system_prompt


def test_effective_system_prompt_includes_profile(monkeypatch, tmp_path: Path):
    import memory.user_profile as up

    profile_file = tmp_path / "user_profile.md"
    profile_file.write_text("偏好：深色主题", encoding="utf-8")
    monkeypatch.setattr(up, "USER_PROFILE_PATH", profile_file)

    agent = Agent()
    prompt = agent.effective_system_prompt()
    assert agent.system_prompt in prompt
    assert "偏好：深色主题" in prompt


@pytest.mark.asyncio
async def test_invoke_injects_profile_into_system_message(monkeypatch, tmp_path: Path):
    import memory.user_profile as up
    import agent.agent as agent_mod

    profile_file = tmp_path / "user_profile.md"
    profile_file.write_text("画像X", encoding="utf-8")
    monkeypatch.setattr(up, "USER_PROFILE_PATH", profile_file)

    async def fake_call_model(context, schemas):
        return {"role": "assistant", "content": "done"}

    monkeypatch.setattr(agent_mod, "call_model_async", fake_call_model)

    agent = agent_mod.Agent()
    await agent.invoke("hi")
    assert "画像X" in agent.context[0]["content"]
```

- [ ] **Step 2: 运行确认失败**

Run: `cd app/engine && uv run pytest tests/test_user_profile.py -k effective -v`
Expected: FAIL —— `AttributeError: 'Agent' object has no attribute 'effective_system_prompt'`

- [ ] **Step 3: 实现**

修改 `app/engine/src/agent/agent.py`：在 import 区加入

```python
from memory.user_profile import UserProfileStore, compose_system_prompt
```

在 `build_schemas` 方法之后、`invoke` 方法之前插入：

```python
    def effective_system_prompt(self) -> str:
        """在当前 system prompt 基础上拼接用户长期画像。"""
        profile = UserProfileStore().read()
        return compose_system_prompt(self.system_prompt, profile)
```

把 `invoke` 中初始化 context 的那行：

```python
        if not self.context:
            self.context.append({"role": "system", "content": self.system_prompt})
```

改为：

```python
        if not self.context:
            self.context.append({"role": "system", "content": self.effective_system_prompt()})
```

- [ ] **Step 4: 运行全部引擎测试**

Run: `cd app/engine && uv run pytest -v`
Expected: PASS（含既有 `test_agent_modular.py` / `test_filesystem_tools.py`）

- [ ] **Step 5: 提交**

```bash
git add app/engine/src/agent/agent.py app/engine/tests/test_user_profile.py
git commit -m "feat(engine): inject user profile into agent system prompt"
```

---

## Part B：桌面端数据根与会话持久化（TypeScript）

> Part B 与 Part A 相互独立，可单独执行。

### Task B1: 引入 vitest 并实现数据根初始化

**Files:**
- Modify: `desktop/package.json`
- Create: `desktop/src/main/dataRoot.ts`
- Test: `desktop/src/main/dataRoot.test.ts`

- [ ] **Step 1: 安装 vitest**

Run: `pnpm --filter desktop add -D vitest`
Expected: `desktop/package.json` devDependencies 出现 `vitest`。

- [ ] **Step 2: 添加测试脚本**

修改 `desktop/package.json` 的 `scripts`，增加一行（放在 `"build"` 之后）：

```json
    "test": "vitest run"
```

- [ ] **Step 3: 写失败测试**

创建 `desktop/src/main/dataRoot.test.ts`：

```ts
import { describe, expect, it } from "vitest";
import { existsSync } from "node:fs";
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { ensureDataRoot } from "./dataRoot";

describe("ensureDataRoot", () => {
  it("只创建 memory 与 sessions 两个目录", async () => {
    const root = await mkdtemp(join(tmpdir(), "test-agent-root-"));

    await ensureDataRoot(root);

    expect(existsSync(join(root, "memory"))).toBe(true);
    expect(existsSync(join(root, "sessions"))).toBe(true);
    expect(existsSync(join(root, "config"))).toBe(false);
    expect(existsSync(join(root, "permission"))).toBe(false);
  });
});
```

- [ ] **Step 4: 运行确认失败**

Run: `pnpm --filter desktop test`
Expected: FAIL —— 无法解析 `./dataRoot`。

- [ ] **Step 5: 实现**

创建 `desktop/src/main/dataRoot.ts`：

```ts
import { homedir } from "node:os";
import { join } from "node:path";
import { mkdir } from "node:fs/promises";

/** 产品领域根（与 Electron 默认 userData 并存）。 */
export const DATA_ROOT = join(homedir(), ".test-agent");
export const MEMORY_DIR = join(DATA_ROOT, "memory");
export const SESSIONS_DIR = join(DATA_ROOT, "sessions");
export const USER_PROFILE_PATH = join(MEMORY_DIR, "user_profile.md");

/** 惰性初始化首期所需目录（memory / sessions），其余目录在对应功能落地时再建。 */
export async function ensureDataRoot(root: string = DATA_ROOT): Promise<void> {
  await mkdir(join(root, "memory"), { recursive: true });
  await mkdir(join(root, "sessions"), { recursive: true });
}
```

- [ ] **Step 6: 运行确认通过**

Run: `pnpm --filter desktop test`
Expected: PASS（1 passed）

- [ ] **Step 7: 提交**

```bash
git add desktop/package.json desktop/pnpm-lock.yaml pnpm-lock.yaml desktop/src/main/dataRoot.ts desktop/src/main/dataRoot.test.ts
git commit -m "feat(desktop): add data root paths and lazy init with vitest"
```

---

### Task B2: `SessionStore`（会话 CRUD）

**Files:**
- Create: `desktop/src/main/sessionStore.ts`
- Test: `desktop/src/main/sessionStore.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `desktop/src/main/sessionStore.test.ts`：

```ts
import { describe, expect, it } from "vitest";
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { SessionStore } from "./sessionStore";

async function tmpStore() {
  const root = await mkdtemp(join(tmpdir(), "test-agent-sessions-"));
  return { root, store: new SessionStore(root) };
}

describe("SessionStore", () => {
  it("空目录返回空列表", async () => {
    const { store } = await tmpStore();
    expect(await store.list()).toEqual([]);
  });

  it("保存 meta 后可列出，且按 updatedAt 倒序", async () => {
    const { store } = await tmpStore();
    await store.saveMeta({ id: "a", title: "会话A", createdAt: "2026-01-01T00:00:00Z", updatedAt: "2026-01-01T00:00:00Z" });
    await store.saveMeta({ id: "b", title: "会话B", createdAt: "2026-01-02T00:00:00Z", updatedAt: "2026-01-02T00:00:00Z" });

    const list = await store.list();
    expect(list.map((m) => m.id)).toEqual(["b", "a"]);
  });

  it("追加消息后可读回，缺失会话返回空数组", async () => {
    const { store } = await tmpStore();
    await store.appendMessage("s1", { key: "m1", role: "user", content: "你好", thoughts: [] });
    await store.appendMessage("s1", { key: "m2", role: "ai", content: "在的", thoughts: [] });

    const messages = await store.readMessages("s1");
    expect(messages).toHaveLength(2);
    expect(messages[1].content).toBe("在的");
    expect(await store.readMessages("nope")).toEqual([]);
  });

  it("删除会话后目录消失", async () => {
    const { store } = await tmpStore();
    await store.saveMeta({ id: "x", title: "X", createdAt: "2026-01-01T00:00:00Z", updatedAt: "2026-01-01T00:00:00Z" });
    await store.delete("x");
    expect(await store.list()).toEqual([]);
  });
});
```

- [ ] **Step 2: 运行确认失败**

Run: `pnpm --filter desktop test`
Expected: FAIL —— 无法解析 `./sessionStore`。

- [ ] **Step 3: 实现**

创建 `desktop/src/main/sessionStore.ts`：

```ts
import { appendFile, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { SESSIONS_DIR } from "./dataRoot";

export interface SessionMeta {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  cwd?: string;
}

export interface SessionMessage {
  key: string;
  role: "user" | "ai";
  content: string;
  thoughts?: unknown[];
}

/** 会话存储：每个会话一个目录，含 meta.json 与 append-only 的 messages.jsonl。 */
export class SessionStore {
  constructor(private readonly root: string = SESSIONS_DIR) {}

  private dir(id: string): string {
    return join(this.root, id);
  }

  async list(): Promise<SessionMeta[]> {
    let ids: string[];
    try {
      ids = await readdir(this.root);
    } catch {
      return [];
    }
    const metas = await Promise.all(ids.map((id) => this.readMeta(id)));
    return metas
      .filter((meta): meta is SessionMeta => meta !== null)
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  }

  async readMeta(id: string): Promise<SessionMeta | null> {
    try {
      const raw = await readFile(join(this.dir(id), "meta.json"), "utf-8");
      return JSON.parse(raw) as SessionMeta;
    } catch {
      return null;
    }
  }

  async readMessages(id: string): Promise<SessionMessage[]> {
    try {
      const raw = await readFile(join(this.dir(id), "messages.jsonl"), "utf-8");
      return raw
        .split("\n")
        .filter((line) => line.trim().length > 0)
        .map((line) => JSON.parse(line) as SessionMessage);
    } catch {
      return [];
    }
  }

  async saveMeta(meta: SessionMeta): Promise<void> {
    const dir = this.dir(meta.id);
    await mkdir(dir, { recursive: true });
    await writeFile(join(dir, "meta.json"), JSON.stringify(meta, null, 2), "utf-8");
  }

  async appendMessage(id: string, message: SessionMessage): Promise<void> {
    const dir = this.dir(id);
    await mkdir(dir, { recursive: true });
    await appendFile(join(dir, "messages.jsonl"), `${JSON.stringify(message)}\n`, "utf-8");
  }

  async delete(id: string): Promise<void> {
    await rm(this.dir(id), { recursive: true, force: true });
  }
}
```

- [ ] **Step 4: 运行确认通过**

Run: `pnpm --filter desktop test`
Expected: PASS（5 passed）

- [ ] **Step 5: 提交**

```bash
git add desktop/src/main/sessionStore.ts desktop/src/main/sessionStore.test.ts
git commit -m "feat(desktop): add SessionStore for meta and messages persistence"
```

---

### Task B3: 主进程 IPC + preload + 类型

**Files:**
- Modify: `desktop/src/main/index.ts`
- Modify: `desktop/src/preload/index.ts`
- Modify: `desktop/src/renderer/src/env.d.ts`

- [ ] **Step 1: 主进程注册初始化与 IPC**

修改 `desktop/src/main/index.ts`：

在 import 区加入

```ts
import { ensureDataRoot } from "./dataRoot";
import { SessionStore } from "./sessionStore";
```

在 `registerIpcHandlers` 的 `dialog:selectDirectory` handler 之后追加：

```ts
  const sessions = new SessionStore();

  ipcMain.handle("sessions:list", () => sessions.list());
  ipcMain.handle("sessions:readMessages", (_event, id: string) => sessions.readMessages(id));
  ipcMain.handle("sessions:saveMeta", (_event, meta) => sessions.saveMeta(meta));
  ipcMain.handle("sessions:appendMessage", (_event, id: string, message) =>
    sessions.appendMessage(id, message)
  );
  ipcMain.handle("sessions:delete", (_event, id: string) => sessions.delete(id));
```

把 whenReady 回调改为 async 并在注册 IPC 前初始化数据根：

```ts
app.whenReady().then(async () => {
  electronApp.setAppUserModelId("com.test-agent.desktop");

  await ensureDataRoot();
  registerIpcHandlers();
```

（其余 whenReady 内代码不变。）

- [ ] **Step 2: preload 暴露 sessions API**

修改 `desktop/src/preload/index.ts`：在顶部加入类型导入

```ts
import type { SessionMessage, SessionMeta } from "../main/sessionStore";
```

把 `const api = {` 对象补上 `sessions` 字段（放在 `dialog` 之后）：

```ts
  sessions: {
    list: (): Promise<SessionMeta[]> => ipcRenderer.invoke("sessions:list"),
    readMessages: (id: string): Promise<SessionMessage[]> =>
      ipcRenderer.invoke("sessions:readMessages", id),
    saveMeta: (meta: SessionMeta): Promise<void> => ipcRenderer.invoke("sessions:saveMeta", meta),
    appendMessage: (id: string, message: SessionMessage): Promise<void> =>
      ipcRenderer.invoke("sessions:appendMessage", id, message),
    delete: (id: string): Promise<void> => ipcRenderer.invoke("sessions:delete", id)
  }
```

- [ ] **Step 3: 渲染层类型声明**

修改 `desktop/src/renderer/src/env.d.ts`：在 `AppApi` 定义前加入接口，并在 `AppApi` 里补 `sessions`：

```ts
export interface SessionMeta {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  cwd?: string;
}

export interface SessionMessage {
  key: string;
  role: "user" | "ai";
  content: string;
  thoughts?: unknown[];
}

export interface AppApi {
  fs: {
    homeDir: () => Promise<string>;
    listDir: (dirPath: string) => Promise<FsEntry[]>;
  };
  dialog: {
    selectDirectory: () => Promise<string | null>;
  };
  sessions: {
    list: () => Promise<SessionMeta[]>;
    readMessages: (id: string) => Promise<SessionMessage[]>;
    saveMeta: (meta: SessionMeta) => Promise<void>;
    appendMessage: (id: string, message: SessionMessage) => Promise<void>;
    delete: (id: string) => Promise<void>;
  };
}
```

- [ ] **Step 4: 类型检查**

Run: `pnpm --filter desktop typecheck`
Expected: PASS（无类型错误）

- [ ] **Step 5: 提交**

```bash
git add desktop/src/main/index.ts desktop/src/preload/index.ts desktop/src/renderer/src/env.d.ts
git commit -m "feat(desktop): wire session IPC and data root init"
```

---

### Task B4: App.vue 从 localStorage 迁移到 IPC

**Files:**
- Modify: `desktop/src/renderer/src/App.vue`

- [ ] **Step 1: 删除 localStorage 常量**

删除 `desktop/src/renderer/src/App.vue` 中这一行：

```ts
const STORAGE_KEY = 'test-agent:sessions';
```

- [ ] **Step 2: 扩展 ChatSession 并新增存储守卫与辅助函数**

把 `ChatSession` 接口改为：

```ts
interface ChatSession {
  key: string;
  label: string;
  threadId: string;
  createdAt: string;
  messages: ChatMessage[];
}
```

在 `const hasFsApi = ...` 下一行加入：

```ts
const hasStoreApi = typeof window !== 'undefined' && !!window.api?.sessions;
```

在 `function createSession` 之前插入：

```ts
function sessionMeta(session: ChatSession): SessionMeta {
  return {
    id: session.key,
    title: session.label,
    createdAt: session.createdAt,
    updatedAt: new Date().toISOString(),
    cwd: workingDir.value || undefined,
  };
}

async function persistMeta(session: ChatSession) {
  if (!hasStoreApi) return;
  try {
    await window.api.sessions.saveMeta(sessionMeta(session));
  } catch {
    // 忽略写入失败，避免影响交互
  }
}

async function persistMessage(session: ChatSession, message: ChatMessage) {
  if (!hasStoreApi) return;
  try {
    await window.api.sessions.appendMessage(session.key, {
      key: message.key,
      role: message.role,
      content: message.content,
      thoughts: message.thoughts,
    });
  } catch {
    // 忽略写入失败，避免影响交互
  }
}
```

- [ ] **Step 3: 改造 createSession / deleteSession**

把 `function createSession(...)` 替换为：

```ts
async function createSession(label = '新会话') {
  const id = uid();
  const session: ChatSession = { key: id, label, threadId: id, createdAt: new Date().toISOString(), messages: [] };
  sessions.value.unshift(session);
  activeKey.value = session.key;
  await persistMeta(session);
  return session;
}
```

把 `function deleteSession(...)` 替换为：

```ts
async function deleteSession(key: string) {
  const index = sessions.value.findIndex((session) => session.key === key);
  if (index === -1) return;
  sessions.value.splice(index, 1);
  if (hasStoreApi) {
    try {
      await window.api.sessions.delete(key);
    } catch {
      // 忽略删除失败
    }
  }
  const next = sessions.value[0];
  if (!next) {
    await createSession();
    return;
  }
  if (activeKey.value === key) activeKey.value = next.key;
}
```

- [ ] **Step 4: 改造 handleSubmit 的持久化**

在 `handleSubmit` 中，把

```ts
  session.messages.push(userMessage, aiMessage);
  if (session.label === '新会话') session.label = text.slice(0, 18);

  // push 后需从响应式数组中取回代理对象，直接改原始对象不会触发视图更新
  const target = session.messages[session.messages.length - 1] ?? aiMessage;
```

替换为：

```ts
  session.messages.push(userMessage, aiMessage);
  if (session.label === '新会话') session.label = text.slice(0, 18);

  // push 后需从响应式数组中取回代理对象，直接改原始对象不会触发视图更新
  const target = session.messages[session.messages.length - 1] ?? aiMessage;

  await persistMessage(session, userMessage);
  await persistMeta(session);
```

并把该函数的 `finally` 块：

```ts
  } finally {
    target.loading = false;
    running.value = false;
  }
```

替换为：

```ts
  } finally {
    target.loading = false;
    running.value = false;
    await persistMessage(session, target);
    await persistMeta(session);
  }
```

- [ ] **Step 5: 删除 localStorage 持久化 watch**

删除 `App.vue` 中的整段：

```ts
watch(
  sessions,
  (value) => localStorage.setItem(STORAGE_KEY, JSON.stringify(value)),
  { deep: true },
);
```

同时把第 2 行的 `watch` 从 import 中移除：

```ts
import { computed, h, onMounted, ref } from 'vue';
```

- [ ] **Step 6: 改造 onMounted 从数据根加载**

把 `onMounted` 替换为：

```ts
onMounted(async () => {
  if (hasStoreApi) {
    try {
      const metas = await window.api.sessions.list();
      sessions.value = await Promise.all(
        metas.map(async (meta) => ({
          key: meta.id,
          label: meta.title,
          threadId: meta.id,
          createdAt: meta.createdAt,
          messages: (await window.api.sessions.readMessages(meta.id)).map((message) => ({
            key: message.key,
            role: message.role,
            content: message.content,
            loading: false,
            thoughts: (message.thoughts ?? []) as ThoughtItem[],
          })),
        })),
      );
    } catch {
      sessions.value = [];
    }
  }

  const first = sessions.value[0];
  if (!first) await createSession();
  else activeKey.value = first.key;

  try {
    const home = await window.api.fs.homeDir();
    await setWorkingDir(home);
  } catch {
    workingDir.value = '';
  }
});
```

- [ ] **Step 7: 类型检查 + 构建**

Run: `pnpm --filter desktop typecheck && pnpm --filter desktop build`
Expected: 均通过。

- [ ] **Step 8: 手工端到端验证**

Run: `pnpm --filter desktop dev`

验证：
1. 首次启动后确认退出：`ls ~/.test-agent` 只含 `memory`、`sessions`。
2. 在界面新建会话并发一条消息；等待回复结束。
3. `cat ~/.test-agent/sessions/*/messages.jsonl` 能看到 user 与 ai 两条记录。
4. 关闭并重新 `pnpm --filter desktop dev`，会话列表与消息被恢复。
5. 确认 `~/.test-agent/` 下未生成 `config`、`permission` 等目录。

- [ ] **Step 9: 提交**

```bash
git add desktop/src/renderer/src/App.vue
git commit -m "feat(desktop): persist chat sessions under data root instead of localStorage"
```

---

## Self-Review

**Spec 覆盖**
- 双目录方案 / 惰性创建 → Task B1（`ensureDataRoot` 仅建 memory、sessions）。
- `memory/user_profile.md` 由 agent 工具读写 → Task A1（store）、A3（工具注册）。
- 注入 system prompt → Task A4。
- 会话记录落 `sessions/<sessionId>/` 替代 localStorage → Task B2、B3、B4。
- `config/permission/user_rules/log/cache/preview` 作为 TODO 不实现 → B1 已验证「其余不生成」。
- userData 不搬迁 → 全部任务均未调用 `app.setPath('userData', ...)`。

**类型一致性**
- `SessionMeta` / `SessionMessage` 在 `sessionStore.ts`（主进程/preload）与 `env.d.ts`（渲染层）保持一致字段。
- IPC 通道名统一为 `sessions:list` / `sessions:readMessages` / `sessions:saveMeta` / `sessions:appendMessage` / `sessions:delete`。
- 引擎侧 `UserProfileStore.read/write` 与工具注册引用一致。

**已知取舍**
- `messages.jsonl` 采用「append-only 已定稿消息」：流式过程中的半成品 AI 消息不落盘，仅在 `finally` 中写入最终态与用户消息，避免重复行。
- 桌面端新增 vitest 仅为纯逻辑模块（dataRoot、sessionStore）提供单测，IPC 与 UI 以端到端手工验证（步骤 B4-8）兜底。
