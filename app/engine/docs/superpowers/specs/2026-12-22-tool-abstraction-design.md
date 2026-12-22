# Spec: Tool 体系重构设计

日期：2026-12-22
状态：待评审

> 本文档定义 test-agent 引擎侧 **Tool 抽象体系**的重构：契约层基座、函数式 `@tool`、
> 统一结果/异常模型、自注册入口、执行器，以及人机协同（interrupt）的接口语义。

---

## 1. 背景与问题

当前 `tools/` 存在四个问题：

1. **抽象不足**：`base.py` 只有一个 `Tool(Protocol)`，没有区分同步/异步执行，没有结果与异常的抽象。
2. **手写 schema**：`registry.py` 用一个大 dict 手写每个工具的 `parameters`，易错且与实现漂移。
3. **注册/执行耦合在一个文件**：10 个工具全部塞在 `registry.py` 的 dict 里。
4. **执行通道重复**：`agent.py` 里存在第三套「查找 + 执行 + try/except」，与 `executor/tool_executor.py`
   重复，且 executor 对 async 工具未 `await`（缺陷）。

---

## 2. 关键决策（已与用户确认）

| 决策点 | 结论 |
| --- | --- |
| 契约层基座 | `Tool(ABC, Generic[P])` 抽象基类，区分 `execute`（同步）/ `aexecute`（异步），一侧默认桥接另一侧 |
| 工具入参 | 统一为 **pydantic 数据模型**，JSON Schema 由 `model_json_schema()` 自动生成，**不再手写** |
| 结果模型 | `ToolResult(BaseModel)`：`ok` / `output` / `error` / `meta`，含 `success()` / `failure()` 构造器 |
| 异常模型 | `ToolError` 基类 + 子类（Validation/Execution/Timeout/NotFound）；基类默认把任意异常归一为 `ok=False` 的 `ToolResult`，**工具可重载**定制 |
| DX 形态 | `@tool` 装饰**函数**：函数名=工具名，docstring=description |
| 函数签名 | **第一个位置参数是 pydantic 模型**，其余（`ctx` / `error_handler` / `interrupt`）全部为关键字参数，按声明名注入 |
| 注册方式 | `@tool` **自注册**（函数定义即登记），开发者不碰注册表；**单一入口 `get_tools()`** |
| 依赖注入 | 不在注册期绑定；由**执行器在调用时构造 `ToolContext` 注入** |
| 执行器 | `ToolExecutor` 为唯一执行通道：查找 → 校验 → 权限钩子(预留) → 超时 → 执行 → 异常归一 |
| interrupt | **事件通知形态**：暂停记录快照 → 用户输入后把「快照 + 新问题」放入下一轮循环 → 前端视觉合并为一次。**本期只落接口 + 占位** |
| 工具文件组织 | 每个工具**单独一个文件**，放在 `tools/builtin/` 下 |
| `get_user` 示例工具 | **删除** |
| 测试迁移 | 3 个测试**直接改写**为面向新 API，不留旧 `FunctionTool` 适配器 |

---

## 3. 分层：契约层 vs DX 层

- **契约层**（引擎内部只认这个）：`Tool(ABC, Generic[P])` 统一对象。执行器、agent、schema 生成只面向它。
- **DX 层**：`@tool` 装饰函数，框架把函数包成一个 `Tool` 契约对象。写工具的人只写函数，不接触契约层。

这样「写工具的体验」与「引擎内部的统一契约」解耦：前者极简，后者稳定可测。

---

## 4. 契约层设计

### 4.1 `Tool` 基类

```python
class Tool(ABC, Generic[P]):
    name: str
    description: str
    Params: ClassVar[type[BaseModel]]      # pydantic 入参模型

    async def aexecute(self, params: P, *, ctx: ToolContext) -> ToolResult:
        # 默认桥接到同步实现，避免阻塞事件循环
        return await asyncio.to_thread(self.execute, params, ctx=ctx)

    def execute(self, params: P, *, ctx: ToolContext) -> ToolResult:
        # 默认桥接到异步实现
        return asyncio.run(self.aexecute(params, ctx=ctx))

    def handle_error(self, exc: Exception) -> ToolResult:
        # 默认：把任意异常归一为 ok=False 的 ToolResult（可被工具重载）
        ...
```

- 子类**至少实现 `execute` / `aexecute` 之一**；另一侧由基类默认桥接。
- `handle_error` 默认实现覆盖「异常 → `ok=False` 结果」的归一；特定工具可重载以定制。

### 4.2 schema 生成

- 由 `Tool.Params.model_json_schema()` 生成 OpenAI function-calling 所需的 `parameters`。
- 不再存在手写 `parameters` 的地方（删除旧 `schemas.py` 的手写路径）。

---

## 5. 函数式 `@tool`（DX 层）

### 5.1 形态

```python
class ReadFileParams(BaseModel):
    path: str = Field(..., description="文件绝对路径")

@tool
def read_file(
    params: ReadFileParams,      # 唯一位置参数
    *,
    ctx: ToolContext,            # 运行上下文（filesystem / stores / thread_id …）
    error_handler: ErrorHandler, # 异常处理（可缺省，走默认归一）
    interrupt: Interrupt,        # 人机协同（事件通知形态）
) -> str:                        # 返回值自动包成 ToolResult.success(output)
    """读取文本文件内容。"""
    return ctx.filesystem.read_file(params.path)
```

### 5.2 规则

- **工具名** = 函数名；**description** = docstring。
- **第一个位置参数**必须是 `BaseModel` 子类；框架用它作为 `Params` 生成 schema 并做入参校验。
- `*` 之后的参数**全部为关键字参数**，框架**只注入函数签名里声明了的**（没写 `interrupt` 就不注入）。
- 可注入项（按名匹配）：
  - `ctx: ToolContext` —— 运行上下文（依赖、线程 id 等）。
  - `error_handler: ErrorHandler` —— 异常处理器。
  - `interrupt: Interrupt` —— 人机协同接口。
- **返回值约定**：
  - 返回 `ToolResult` → 原样透传。
  - 返回其它类型（`str` / `dict` / …） → 自动包 `ToolResult.success(output=返回值)`。
- 函数可以是同步或异步；`@tool` 包装时按是否为协程函数选择实现 `execute` 或 `aexecute`。

### 5.3 装饰器职责

1. 读取函数签名，校验第一个位置参数是 `BaseModel` 子类。
2. 取函数名作 `name`、docstring 作 `description`。
3. 生成一个继承 `Tool[Params]` 的包装类实例。
4. **将实例自注册**进默认注册表（见第 7 节）。
5. 返回原函数或其包装（可选：返回函数本身以便直接单测调用）。

---

## 6. 结果与异常模型

### 6.1 `ToolResult`

```python
class ToolResult(BaseModel):
    ok: bool
    output: Any = None
    error: Optional[str] = None
    meta: dict = Field(default_factory=dict)

    @classmethod
    def success(cls, output: Any = None, **meta) -> "ToolResult": ...
    @classmethod
    def failure(cls, error: str, **meta) -> "ToolResult": ...
```

### 6.2 异常层级

```text
ToolError(Exception)              # 基类
├── ToolValidationError           # 入参校验失败
├── ToolExecutionError            # 工具执行期错误
├── ToolTimeoutError              # 执行超时
└── ToolNotFoundError             # 注册表中找不到工具
```

- `Tool.handle_error(exc)` 默认把上述任意异常（含未预期异常）归一为 `ok=False` 的 `ToolResult`，
  错误信息放进 `error` 字段。
- 工具可重载 `handle_error` 定制（例如把某个异常映射为可重试提示）。

---

## 7. 注册：`@tool` 自注册 + 单一入口

- `@tool` 装饰器**既是标记也是自注册**：函数定义那一刻即登记进全局默认注册表（key = 函数名）。
- **开发者完全不触碰注册表**，只写 `@tool` 函数。
- 导入 `tools.builtin` 包时，各工具文件的 `@tool` 自动完成收集。
- **单一入口**：`tools.get_tools()` → 返回全部 `Tool` 契约对象，供 agent / api 直接使用。
- **依赖不在注册期绑定**：`ctx`（filesystem / stores / thread_id…）由**执行器调用时构造 `ToolContext` 注入**，
  因此注册表本身只存 Tool 对象，天然干净，无需 `deps` 参数。
- **测试隔离**：注册表内部提供 `register()` / `reset()` 供单测使用（不作为业务开发 API 暴露）。

---

## 8. 执行器 `ToolExecutor`

唯一执行通道（删除 `agent.py` 内的第三套查找执行逻辑）：

```text
execute(tool_name, raw_arguments) ->
  1. 查找        registry 中按名取 Tool，找不到 -> ToolNotFoundError
  2. 校验        Tool.Params.model_validate(raw_arguments)，失败 -> ToolValidationError
  3. 权限钩子    预留（no-op hook，签名先定好）
  4. 超时        按工具/默认超时包裹执行
  5. 执行        await tool.aexecute(params, ctx=ctx)（统一异步路径）
  6. 异常归一    捕获异常 -> tool.handle_error(exc) -> ToolResult
  返回 ToolResult
```

- 执行器持有 `ToolContext` 的依赖来源（filesystem、stores 等），调用时构造并注入。
- 超时钩子与权限钩子本期均为**预留**：定义接口/参数位置，实现为 no-op 或简单超时。

---

## 9. 人机协同 `Interrupt`（事件通知形态）

### 9.1 语义（用户定义，锁定）

1. 工具调用 `interrupt.xxx()`（如 `confirm` / `select` / `finish_and_ask`）时，**不阻塞等待**，
   而是**记录快照**（当前 tool call、params、已产出的部分状态）并向上发出 `interrupt` 事件。
2. 用户输入后，引擎把 **「快照 + 新用户问题」** 一并放入**下一轮 agent 循环**继续跑。
3. **前端把这两轮循环视觉合并为一次**，看起来无中断。

### 9.2 本期范围

- 定义 `Interrupt` 协议 + `interrupt` 事件类型 + 快照数据结构。
- 实现层先留**占位**：调用即抛出「未接入」或返回占位事件，**不接前端合并逻辑**。
- 待后续单独 spec 落地完整交互。

---

## 10. 目录结构

```text
app/engine/src/tools/
├── __init__.py          # 导出 get_tools / Tool / ToolResult / @tool 等公共 API
├── base.py              # Tool 契约基类
├── result.py            # ToolResult
├── errors.py            # ToolError 及子类
├── decorator.py         # @tool
├── context.py           # ToolContext / ErrorHandler / Interrupt 协议
├── registry.py          # 自注册表 + get_tools() 单一入口
└── builtin/             # 每个工具一个文件
    ├── __init__.py      # 导入各工具以触发自注册
    ├── read_file.py
    ├── write_file.py
    ├── edit_file.py
    ├── list_dir.py
    ├── glob_files.py
    ├── grep_text.py
    ├── read_user_profile.py
    ├── update_user_profile.py
    └── web_search.py
```

**删除**：旧 `wrapper.py`（`FunctionTool`）、旧 `schemas.py`（手写 schema 路径）、dict 版 `registry.py`。

---

## 11. 迁移面

| 位置 | 改动 |
| --- | --- |
| `tools/base.py` | 由 `Protocol` 重写为 `ABC, Generic[P]` |
| `tools/wrapper.py` | 删除，能力由 `decorator.py` 承接 |
| `tools/schemas.py` | 删除，schema 由 `Params.model_json_schema()` 生成 |
| `tools/registry.py` | 重写为自注册表 + `get_tools()` |
| `tools/builtin/*` | 新增 9 个工具文件（`get_user` 删除） |
| `executor/tool_executor.py` | 重写为基于 `ToolExecutor` + `ToolResult` |
| `agent/agent.py` | 删除第三套查找/执行/try-except，统一走 executor；schema 走新生成器 |
| `app/api/main.py` | 去掉 `FunctionTool`/`TOOLS` 组装，改用 `get_tools()` |
| `app/engine/main.py` | 去掉遍历 `TOOLS` 构造 `FunctionTool` |
| `pyproject.toml` | 新增依赖 `pydantic`（`uv add pydantic`） |
| `tests/test_agent_modular.py` | 改写为新 API |
| `tests/test_filesystem_tools.py` | 改写为面向 `get_tools()` / 新执行器 |
| `tests/test_user_profile.py` | 改写为面向新 API |

---

## 12. 验收标准

1. 写一个新的内置工具只需：新建 `builtin/xxx.py`，写 `@tool` 函数 + pydantic 模型，**无需改任何注册代码**。
2. `tools.get_tools()` 返回全部工具契约对象；每个工具的 JSON Schema 由 pydantic 模型自动生成。
3. 工具返回普通值会被包成 `ToolResult.success`；抛异常会被归一为 `ok=False` 的 `ToolResult`，
   且工具可重载 `handle_error` 定制。
4. agent 内不再有独立的工具查找/执行逻辑；统一走 `ToolExecutor`。
5. 现有 3 个测试改写后全部通过；`get_user` 已移除。
6. `interrupt` 接口与事件类型已定义（占位实现），不影响现有执行路径。

---

## 13. 不在本次范围（YAGNI）

- 不接 interrupt 的前端「合并两轮」交互逻辑。
- 不实现真正的权限校验（仅预留钩子）。
- 不做工具的多级/插件式注册、热加载。
- 不引入同步/异步两套执行器的显式分离（基类桥接足够）。
