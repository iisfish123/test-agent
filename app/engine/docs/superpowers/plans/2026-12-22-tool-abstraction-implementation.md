# Tool 体系重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把引擎侧 Tool 体系重构为「契约层 `Tool` 基类 + 函数式 `@tool` 自注册 + `ToolExecutor` 统一执行」，工具入参统一为 pydantic 模型，每个工具拆分独立文件。

**Architecture:** 契约层 `Tool(ABC, Generic[P])` 定义 `execute`/`aexecute` 与 `handle_error`；DX 层 `@tool` 装饰函数（函数名=工具名、docstring=description、首参 pydantic 模型），装饰即自注册进全局注册表；`get_tools()` 为唯一入口；`ToolExecutor` 是唯一执行通道（查找 → pydantic 校验 → 超时 → 执行 → 异常归一为 `ToolResult`）。`interrupt` 本期只落协议 + 占位实现。

**Tech Stack:** Python 3.13、pydantic v2、pytest + pytest-asyncio、uv。

**参考 spec:** `app/engine/docs/superpowers/specs/2026-12-22-tool-abstraction-design.md`

**工作目录约定:** 所有命令默认在 `/Users/lkz/练习/test-agent/app/engine` 下执行。测试文件顶部统一用 `sys.path.append(<engine>/src)` 追加导入路径（与现有测试一致）。

---

## File Structure

**新增（engine/src/tools/）**
- `result.py` — `ToolResult`（pydantic 模型）
- `errors.py` — `ToolError` 及 4 个子类
- `context.py` — `ToolContext`、`Interrupt` 协议、`PlaceholderInterrupt`、`ErrorHandler` 协议
- `decorator.py` — `@tool` 装饰器 + `FunctionTool` 包装类
- `builtin/__init__.py` — 导入全部工具模块触发自注册
- `builtin/read_file.py`、`write_file.py`、`edit_file.py`、`list_dir.py`、`glob_files.py`、`grep_text.py`、`read_user_profile.py`、`update_user_profile.py`、`web_search.py`

**重写**
- `tools/base.py` — 由 `Protocol` 改为 `Tool(ABC, Generic[P])`
- `tools/registry.py` — 由 dict 改为自注册表 + `get_tools()`
- `tools/__init__.py` — 导出公共 API
- `executor/tool_executor.py` — 由 `execute_tool()` 改为 `ToolExecutor` 类
- `agent/agent.py` — schema 生成 + 执行统一走新体系

**删除**
- `tools/wrapper.py`、`tools/schemas.py`

**迁移**
- `app/api/main.py`、`app/engine/main.py`
- `tests/test_agent_modular.py`、`tests/test_filesystem_tools.py`、`tests/test_user_profile.py`
- `pyproject.toml`（加 pydantic 依赖、加 `tools.builtin` 包）

**新增测试**
- `tests/test_tool_core.py`、`tests/test_tool_base.py`、`tests/test_tool_registry.py`、`tests/test_tool_decorator.py`、`tests/test_tool_executor.py`

---

## Task 1: 添加 pydantic 依赖

**Files:**
- Modify: `app/engine/pyproject.toml`

- [ ] **Step 1: 安装依赖**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv add pydantic
```
Expected: `pyproject.toml` 的 `dependencies` 增加 `pydantic>=2.x`，`uv.lock` 更新。

- [ ] **Step 2: 验证可导入**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run python -c "import pydantic; print(pydantic.VERSION)"
```
Expected: 打印 `2.x.x`。

- [ ] **Step 3: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/pyproject.toml app/engine/uv.lock && git commit -m "chore(engine): 引入 pydantic 依赖"
```

---

## Task 2: 契约基础类型（ToolResult / errors / context）

**Files:**
- Create: `app/engine/src/tools/result.py`
- Create: `app/engine/src/tools/errors.py`
- Create: `app/engine/src/tools/context.py`
- Test: `app/engine/tests/test_tool_core.py`

- [ ] **Step 1: 写失败测试 `tests/test_tool_core.py`**

```python
import os
import sys

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from filesystem.local import LocalFileSystem
from memory.user_profile import UserProfileStore
from tools.context import PlaceholderInterrupt, ToolContext
from tools.errors import (
    ToolError,
    ToolExecutionError,
    ToolNotFoundError,
    ToolTimeoutError,
    ToolValidationError,
)
from tools.result import ToolResult


def test_tool_result_success():
    result = ToolResult.success("hello")
    assert result.ok is True
    assert result.output == "hello"
    assert result.error is None
    assert result.meta == {}


def test_tool_result_failure():
    result = ToolResult.failure("boom", error_type="X")
    assert result.ok is False
    assert result.output is None
    assert result.error == "boom"
    assert result.meta == {"error_type": "X"}


def test_tool_error_hierarchy():
    for cls in (
        ToolValidationError,
        ToolExecutionError,
        ToolTimeoutError,
        ToolNotFoundError,
    ):
        assert issubclass(cls, ToolError)


def test_tool_context_defaults():
    ctx = ToolContext(filesystem=LocalFileSystem(), user_profile=UserProfileStore())
    assert isinstance(ctx.interrupt, PlaceholderInterrupt)
    assert ctx.thread_id == "default"
```

- [ ] **Step 2: 跑测试确认失败**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_core.py -v
```
Expected: FAIL，`ModuleNotFoundError: No module named 'tools.result'`。

- [ ] **Step 3: 写 `src/tools/result.py`**

```python
from typing import Any, Optional

from pydantic import BaseModel, Field


class ToolResult(BaseModel):
    """工具执行结果的统一契约。"""

    ok: bool
    output: Any = None
    error: Optional[str] = None
    meta: dict = Field(default_factory=dict)

    @classmethod
    def success(cls, output: Any = None, **meta: Any) -> "ToolResult":
        return cls(ok=True, output=output, meta=meta)

    @classmethod
    def failure(cls, error: str, **meta: Any) -> "ToolResult":
        return cls(ok=False, error=error, meta=meta)
```

- [ ] **Step 4: 写 `src/tools/errors.py`**

```python
class ToolError(Exception):
    """工具相关异常基类。"""


class ToolValidationError(ToolError):
    """工具入参校验失败。"""


class ToolExecutionError(ToolError):
    """工具执行期错误。"""


class ToolTimeoutError(ToolError):
    """工具执行超时。"""


class ToolNotFoundError(ToolError):
    """注册表中找不到工具。"""
```

- [ ] **Step 5: 写 `src/tools/context.py`**

```python
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from filesystem.base import FileSystem
from memory.user_profile import UserProfileStore

from .result import ToolResult


@runtime_checkable
class Interrupt(Protocol):
    """人机协同接口（事件通知形态，本期为占位）。"""

    async def confirm(self, prompt: str) -> bool: ...

    async def select(self, prompt: str, options: list[str]) -> list[str]: ...

    async def finish_and_ask(self, question: str) -> None: ...


class PlaceholderInterrupt:
    """占位实现：调用即抛未接入。"""

    async def confirm(self, prompt: str) -> bool:
        raise NotImplementedError("interrupt 尚未接入")

    async def select(self, prompt: str, options: list[str]) -> list[str]:
        raise NotImplementedError("interrupt 尚未接入")

    async def finish_and_ask(self, question: str) -> None:
        raise NotImplementedError("interrupt 尚未接入")


@runtime_checkable
class ErrorHandler(Protocol):
    """工具内部可手动调用的异常处理器。"""

    def __call__(self, exc: Exception) -> ToolResult: ...


@dataclass
class ToolContext:
    """工具运行上下文：承载依赖与线程信息。"""

    filesystem: FileSystem
    user_profile: UserProfileStore
    thread_id: str = "default"
    interrupt: Interrupt = field(default_factory=PlaceholderInterrupt)
```

- [ ] **Step 6: 跑测试确认通过**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_core.py -v
```
Expected: 4 passed。

- [ ] **Step 7: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/src/tools/result.py app/engine/src/tools/errors.py app/engine/src/tools/context.py app/engine/tests/test_tool_core.py && git commit -m "feat(tools): 新增 ToolResult/异常层级/ToolContext 基础类型"
```

---

## Task 3: Tool 契约基类

**Files:**
- Modify: `app/engine/src/tools/base.py`（整文件重写）
- Test: `app/engine/tests/test_tool_base.py`

- [ ] **Step 1: 写失败测试 `tests/test_tool_base.py`**

```python
import os
import sys

import pytest
from pydantic import BaseModel

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from filesystem.local import LocalFileSystem
from memory.user_profile import UserProfileStore
from tools.base import Tool
from tools.context import ToolContext
from tools.result import ToolResult


class EchoParams(BaseModel):
    text: str


class SyncEchoTool(Tool[EchoParams]):
    name = "sync_echo"
    description = "回显文本"
    Params = EchoParams

    def execute(self, params: EchoParams, *, ctx: ToolContext) -> ToolResult:
        return ToolResult.success(params.text)


class AsyncEchoTool(Tool[EchoParams]):
    name = "async_echo"
    description = "回显文本"
    Params = EchoParams

    async def aexecute(self, params: EchoParams, *, ctx: ToolContext) -> ToolResult:
        return ToolResult.success(params.text.upper())


@pytest.fixture
def ctx() -> ToolContext:
    return ToolContext(filesystem=LocalFileSystem(), user_profile=UserProfileStore())


@pytest.mark.asyncio
async def test_sync_tool_bridges_to_aexecute(ctx):
    result = await SyncEchoTool().aexecute(EchoParams(text="hi"), ctx=ctx)
    assert result.ok is True
    assert result.output == "hi"


@pytest.mark.asyncio
async def test_async_tool_aexecute(ctx):
    result = await AsyncEchoTool().aexecute(EchoParams(text="hi"), ctx=ctx)
    assert result.ok is True
    assert result.output == "HI"


def test_handle_error_normalizes_exception():
    result = SyncEchoTool().handle_error(ValueError("bad"))
    assert result.ok is False
    assert result.error == "bad"
    assert result.meta["error_type"] == "ValueError"


def test_to_openai_schema_uses_pydantic():
    schema = SyncEchoTool().to_openai_schema()
    assert schema["type"] == "function"
    assert schema["function"]["name"] == "sync_echo"
    assert schema["function"]["description"] == "回显文本"
    assert schema["function"]["parameters"]["properties"]["text"]["type"] == "string"
```

- [ ] **Step 2: 跑测试确认失败**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_base.py -v
```
Expected: FAIL（`Tool` 无 `aexecute`/`to_openai_schema`，或 `Protocol` 无法实例化）。

- [ ] **Step 3: 整文件重写 `src/tools/base.py`**

```python
import asyncio
from abc import ABC
from typing import Any, ClassVar, Dict, Generic, TypeVar

from pydantic import BaseModel

from .context import ToolContext
from .result import ToolResult

P = TypeVar("P", bound=BaseModel)


class Tool(ABC, Generic[P]):
    """工具契约基类。

    子类至少实现 execute（同步）或 aexecute（异步）之一，另一侧由基类桥接。
    """

    name: str
    description: str
    Params: ClassVar[type[BaseModel]]

    async def aexecute(self, params: P, *, ctx: ToolContext) -> ToolResult:
        # 默认桥接到同步实现，避免阻塞事件循环
        return await asyncio.to_thread(lambda: self.execute(params, ctx=ctx))

    def execute(self, params: P, *, ctx: ToolContext) -> ToolResult:
        # 默认桥接到异步实现
        return asyncio.run(self.aexecute(params, ctx=ctx))

    def handle_error(self, exc: Exception) -> ToolResult:
        """默认把任意异常归一为 ok=False 的结果；子类可重载。"""
        return ToolResult.failure(str(exc), error_type=type(exc).__name__)

    def to_openai_schema(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.Params.model_json_schema(),
            },
        }
```

- [ ] **Step 4: 跑测试确认通过**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_base.py -v
```
Expected: 4 passed。

- [ ] **Step 5: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/src/tools/base.py app/engine/tests/test_tool_base.py && git commit -m "feat(tools): 重写 Tool 契约基类(execute/aexecute/handle_error/schema)"
```

---

## Task 4: 注册表（自注册 + get_tools 单一入口）

**Files:**
- Modify: `app/engine/src/tools/registry.py`（整文件重写）
- Test: `app/engine/tests/test_tool_registry.py`

- [ ] **Step 1: 写失败测试 `tests/test_tool_registry.py`**

```python
import os
import sys

import pytest
from pydantic import BaseModel

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from tools.base import Tool
from tools.errors import ToolNotFoundError
from tools.registry import all_tools, get, register


class DummyParams(BaseModel):
    pass


class DummyTool(Tool[DummyParams]):
    name = "dummy"
    description = "dummy"
    Params = DummyParams


def test_register_then_get():
    dummy = DummyTool()
    register(dummy)
    assert get("dummy") is dummy
    assert dummy in all_tools()


def test_get_missing_raises():
    with pytest.raises(ToolNotFoundError):
        get("no_such_tool")
```

- [ ] **Step 2: 跑测试确认失败**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_registry.py -v
```
Expected: FAIL（导入 `all_tools` 失败）。

- [ ] **Step 3: 整文件重写 `src/tools/registry.py`**

```python
from typing import Dict, List

from .base import Tool
from .errors import ToolNotFoundError

_REGISTRY: Dict[str, Tool] = {}
_builtins_loaded = False


def register(tool_obj: Tool) -> None:
    """登记一个工具（同名覆盖）。"""
    _REGISTRY[tool_obj.name] = tool_obj


def get(name: str) -> Tool:
    """按名取工具；不存在抛 ToolNotFoundError。"""
    _load_builtins()
    tool = _REGISTRY.get(name)
    if tool is None:
        raise ToolNotFoundError(f"Tool not found: {name}")
    return tool


def all_tools() -> List[Tool]:
    """返回当前注册表内全部工具（不含自动加载 builtin）。"""
    return list(_REGISTRY.values())


def get_tools() -> List[Tool]:
    """唯一入口：确保 builtin 已加载后返回全部工具。"""
    _load_builtins()
    return all_tools()


def reset() -> None:
    """清空注册表（仅供单测使用）。"""
    _REGISTRY.clear()


def _load_builtins() -> None:
    global _builtins_loaded
    if not _builtins_loaded:
        # 导入 builtin 包会触发各工具模块的 @tool 自注册
        from tools import builtin  # noqa: F401

        _builtins_loaded = True
```

- [ ] **Step 4: 跑测试确认通过**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_registry.py -v
```
Expected: 2 passed。

> 注：此步 `from tools import builtin` 会因 `builtin/__init__.py` 尚不存在而报错——若报 `ModuleNotFoundError`，先建空的 `src/tools/builtin/__init__.py` 再跑，Task 6 会填充其内容。

- [ ] **Step 5: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/src/tools/registry.py app/engine/src/tools/builtin/__init__.py app/engine/tests/test_tool_registry.py && git commit -m "feat(tools): 注册表改为自注册 + get_tools 单一入口"
```

---

## Task 5: `@tool` 装饰器 + FunctionTool

**Files:**
- Create: `app/engine/src/tools/decorator.py`
- Test: `app/engine/tests/test_tool_decorator.py`

- [ ] **Step 1: 写失败测试 `tests/test_tool_decorator.py`**

```python
import os
import sys

import pytest
from pydantic import BaseModel

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from filesystem.local import LocalFileSystem
from memory.user_profile import UserProfileStore
from tools.context import ToolContext
from tools.decorator import tool
from tools.registry import get
from tools.result import ToolResult


class GreetParams(BaseModel):
    name: str


@tool
def greet(params: GreetParams, *, ctx) -> str:
    """打招呼"""
    return f"hi {params.name}"


@tool
async def greet_async(params: GreetParams) -> str:
    """异步打招呼"""
    return params.name.upper()


@tool
def whoami(params: GreetParams, *, ctx) -> str:
    """返回上下文线程 id"""
    return ctx.thread_id


@tool
def explicit_failure(params: GreetParams) -> ToolResult:
    """直接返回结果对象"""
    return ToolResult.failure("nope")


@pytest.fixture
def ctx() -> ToolContext:
    return ToolContext(filesystem=LocalFileSystem(), user_profile=UserProfileStore())


def test_decorated_function_is_registered():
    registered = get("greet")
    assert registered.description == "打招呼"
    assert registered.Params is GreetParams


@pytest.mark.asyncio
async def test_sync_tool_wrapped_into_tool_result(ctx):
    result = await get("greet").aexecute(GreetParams(name="Tom"), ctx=ctx)
    assert isinstance(result, ToolResult)
    assert result.ok is True
    assert result.output == "hi Tom"


@pytest.mark.asyncio
async def test_async_tool_wrapped_into_tool_result(ctx):
    result = await get("greet_async").aexecute(GreetParams(name="tom"), ctx=ctx)
    assert result.ok is True
    assert result.output == "TOM"


@pytest.mark.asyncio
async def test_ctx_injected_by_keyword(ctx):
    result = await get("whoami").aexecute(GreetParams(name="x"), ctx=ctx)
    assert result.output == "default"


@pytest.mark.asyncio
async def test_tool_result_passthrough(ctx):
    result = await get("explicit_failure").aexecute(GreetParams(name="x"), ctx=ctx)
    assert result.ok is False
    assert result.error == "nope"


def test_first_param_must_be_pydantic_model():
    with pytest.raises(TypeError):

        @tool
        def bad(x):  # noqa: ANN001
            """坏工具"""
```

- [ ] **Step 2: 跑测试确认失败**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_decorator.py -v
```
Expected: FAIL（`ModuleNotFoundError: No module named 'tools.decorator'`）。

- [ ] **Step 3: 写 `src/tools/decorator.py`**

```python
import asyncio
import inspect
from typing import Any, Callable, Set, TypeVar

from pydantic import BaseModel

from .base import Tool
from .context import ToolContext
from .registry import register
from .result import ToolResult

P = TypeVar("P", bound=BaseModel)


class _ToolErrorHandler:
    """把「调用工具的 handle_error」包装成可注入的 error_handler。"""

    def __init__(self, tool: "FunctionTool") -> None:
        self._tool = tool

    def __call__(self, exc: Exception) -> ToolResult:
        return self._tool.handle_error(exc)


class FunctionTool(Tool[BaseModel]):
    """把普通函数包装成 Tool 契约对象。"""

    def __init__(
        self,
        func: Callable[..., Any],
        name: str,
        description: str,
        params_model: type[BaseModel],
        kwonly: Set[str],
        is_async: bool,
    ) -> None:
        self.func = func
        self.name = name
        self.description = description
        self.Params = params_model
        self._kwonly = kwonly
        self._is_async = is_async

    def _build_kwargs(self, ctx: ToolContext) -> dict:
        kwargs: dict = {}
        if "ctx" in self._kwonly:
            kwargs["ctx"] = ctx
        if "error_handler" in self._kwonly:
            kwargs["error_handler"] = _ToolErrorHandler(self)
        if "interrupt" in self._kwonly:
            kwargs["interrupt"] = ctx.interrupt
        return kwargs

    async def aexecute(self, params: BaseModel, *, ctx: ToolContext) -> ToolResult:
        kwargs = self._build_kwargs(ctx)
        if self._is_async:
            result = await self.func(params, **kwargs)
        else:
            result = await asyncio.to_thread(lambda: self.func(params, **kwargs))
        if isinstance(result, ToolResult):
            return result
        return ToolResult.success(result)


def tool(func: Callable[..., Any]) -> Callable[..., Any]:
    """把函数标记为工具并自注册；返回原函数以便直接调用/测试。"""
    signature = inspect.signature(func)
    params = list(signature.parameters.values())
    if not params:
        raise TypeError(f"工具函数 {func.__name__} 至少需要一个 pydantic 模型位置参数")

    first = params[0]
    if first.kind not in (
        inspect.Parameter.POSITIONAL_ONLY,
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
    ):
        raise TypeError(f"工具函数 {func.__name__} 的第一个参数必须是位置参数")
    if not (isinstance(first.annotation, type) and issubclass(first.annotation, BaseModel)):
        raise TypeError(f"工具函数 {func.__name__} 的第一个位置参数必须是 pydantic 模型")

    kwonly = {p.name for p in params[1:] if p.kind == inspect.Parameter.KEYWORD_ONLY}

    instance = FunctionTool(
        func=func,
        name=func.__name__,
        description=inspect.getdoc(func) or "",
        params_model=first.annotation,
        kwonly=kwonly,
        is_async=inspect.iscoroutinefunction(func),
    )
    register(instance)
    return func
```

- [ ] **Step 4: 跑测试确认通过**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_decorator.py -v
```
Expected: 6 passed。

- [ ] **Step 5: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/src/tools/decorator.py app/engine/tests/test_tool_decorator.py && git commit -m "feat(tools): 新增 @tool 装饰器与 FunctionTool 包装"
```

---

## Task 6: 拆分 builtin 工具（9 个文件）

**Files:**
- Create: `app/engine/src/tools/builtin/read_file.py`、`write_file.py`、`edit_file.py`、`list_dir.py`、`glob_files.py`、`grep_text.py`、`read_user_profile.py`、`update_user_profile.py`、`web_search.py`
- Modify: `app/engine/src/tools/builtin/__init__.py`
- Test: `app/engine/tests/test_builtin_tools.py`

- [ ] **Step 1: 写失败测试 `tests/test_builtin_tools.py`**

```python
import os
import sys

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from tools.registry import get_tools

EXPECTED = {
    "list_dir",
    "glob_files",
    "grep_text",
    "read_file",
    "write_file",
    "edit_file",
    "read_user_profile",
    "update_user_profile",
    "web_search",
}


def test_builtin_tools_registered():
    names = {t.name for t in get_tools()}
    assert EXPECTED <= names


def test_each_builtin_has_schema():
    for tool_obj in get_tools():
        schema = tool_obj.to_openai_schema()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == tool_obj.name
        assert "parameters" in schema["function"]


def test_get_user_removed():
    names = {t.name for t in get_tools()}
    assert "get_user" not in names
```

- [ ] **Step 2: 跑测试确认失败**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_builtin_tools.py -v
```
Expected: FAIL（builtin 工具尚未注册）。

- [ ] **Step 3: 写 `src/tools/builtin/read_file.py`**

```python
from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class ReadFileParams(BaseModel):
    path: str = Field(..., description="要读取的文件绝对路径")


@tool
def read_file(params: ReadFileParams, *, ctx: ToolContext) -> str:
    """读取文本文件内容。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.read_file(params.path)
```

- [ ] **Step 4: 写 `src/tools/builtin/write_file.py`**

```python
from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class WriteFileParams(BaseModel):
    path: str = Field(..., description="要写入的文件绝对路径")
    content: str = Field(..., description="完整文件内容")


@tool
def write_file(params: WriteFileParams, *, ctx: ToolContext) -> dict:
    """写入文本文件，会覆盖已有内容并自动创建父目录。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.write_file(params.path, params.content)
```

- [ ] **Step 5: 写 `src/tools/builtin/edit_file.py`**

```python
from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class EditFileParams(BaseModel):
    path: str = Field(..., description="要编辑的文件绝对路径")
    old_text: str = Field(..., description="要被替换的原文片段，不能为空")
    new_text: str = Field(..., description="替换后的新文本")
    replace_all: bool = Field(False, description="是否替换所有匹配项，默认 false")


@tool
def edit_file(params: EditFileParams, *, ctx: ToolContext) -> dict:
    """编辑文本文件，将 old_text 替换为 new_text。默认只替换第一次出现；path 必须是绝对路径。"""
    return ctx.filesystem.edit_file(
        params.path, params.old_text, params.new_text, params.replace_all
    )
```

- [ ] **Step 6: 写 `src/tools/builtin/list_dir.py`**

```python
from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class ListDirParams(BaseModel):
    path: str = Field(..., description="要列出的目录绝对路径")


@tool
def list_dir(params: ListDirParams, *, ctx: ToolContext) -> list:
    """列出指定目录下的文件和子目录。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.list_dir(params.path)
```

- [ ] **Step 7: 写 `src/tools/builtin/glob_files.py`**

```python
from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class GlobFilesParams(BaseModel):
    pattern: str = Field(
        ..., description="绝对路径 glob 模式，例如 /path/to/project/**/*.py"
    )


@tool
def glob_files(params: GlobFilesParams, *, ctx: ToolContext) -> list:
    """按 glob 模式查找文件。pattern 必须是绝对路径 glob；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.glob_files(params.pattern)
```

- [ ] **Step 8: 写 `src/tools/builtin/grep_text.py`**

```python
from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class GrepTextParams(BaseModel):
    pattern: str = Field(..., description="要搜索的正则表达式")
    path: str = Field(..., description="要搜索的文件或目录绝对路径")


@tool
def grep_text(params: GrepTextParams, *, ctx: ToolContext) -> list:
    """在文件或目录中用正则表达式搜索文本。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.grep_text(params.pattern, params.path)
```

- [ ] **Step 9: 写 `src/tools/builtin/read_user_profile.py`**

```python
from pydantic import BaseModel

from tools.context import ToolContext
from tools.decorator import tool


class ReadUserProfileParams(BaseModel):
    pass


@tool
def read_user_profile(params: ReadUserProfileParams, *, ctx: ToolContext):
    """读取用户长期画像（memory/user_profile.md）。当需要了解用户偏好、背景或历史约定时调用。"""
    return ctx.user_profile.read()
```

- [ ] **Step 10: 写 `src/tools/builtin/update_user_profile.py`**

```python
from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class UpdateUserProfileParams(BaseModel):
    content: str = Field(..., description="完整的用户画像 Markdown 内容")


@tool
def update_user_profile(params: UpdateUserProfileParams, *, ctx: ToolContext) -> dict:
    """覆盖写入用户长期画像（memory/user_profile.md）。当用户表达了值得长期记住的偏好/背景/约定时调用，content 为完整的 Markdown 文本。"""
    return ctx.user_profile.write(params.content)
```

- [ ] **Step 11: 写 `src/tools/builtin/web_search.py`**

```python
import httpx
from pydantic import BaseModel, Field

from config.config import Config
from tools.decorator import tool


class WebSearchParams(BaseModel):
    query: str = Field(..., description="搜索关键词")
    count: int = Field(5, description="返回结果数量")


@tool
async def web_search(params: WebSearchParams) -> dict:
    """联网搜索工具，返回搜索结果的摘要。"""
    Config.validate()
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.deepseek.com/v1/tools/search",
            headers={
                "Authorization": f"Bearer {Config.API_KEY}",
                "Content-Type": "application/json",
            },
            json={"query": params.query, "count": params.count, "need_content": True},
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()
```

- [ ] **Step 12: 写 `src/tools/builtin/__init__.py`**

```python
from tools.builtin import (  # noqa: F401
    edit_file,
    glob_files,
    grep_text,
    list_dir,
    read_file,
    read_user_profile,
    update_user_profile,
    web_search,
    write_file,
)
```

- [ ] **Step 13: 跑测试确认通过**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_builtin_tools.py tests/test_tool_registry.py tests/test_tool_decorator.py -v
```
Expected: 全部 passed。

- [ ] **Step 14: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/src/tools/builtin app/engine/tests/test_builtin_tools.py && git commit -m "feat(tools): 拆分 9 个 builtin 工具为独立文件(移除 get_user)"
```

---

## Task 7: ToolExecutor 统一执行器

**Files:**
- Modify: `app/engine/src/executor/tool_executor.py`（整文件重写）
- Test: `app/engine/tests/test_tool_executor.py`

- [ ] **Step 1: 写失败测试 `tests/test_tool_executor.py`**

```python
import asyncio
import os
import sys

import pytest
from pydantic import BaseModel

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from executor.tool_executor import ToolExecutor
from filesystem.local import LocalFileSystem
from memory.user_profile import UserProfileStore
from tools.context import ToolContext
from tools.decorator import tool


class NumParams(BaseModel):
    value: int


@tool
def double(params: NumParams) -> int:
    """翻倍"""
    return params.value * 2


@tool
async def slow(params: NumParams) -> int:
    """慢工具"""
    await asyncio.sleep(0.2)
    return params.value


@pytest.fixture
def executor() -> ToolExecutor:
    ctx = ToolContext(filesystem=LocalFileSystem(), user_profile=UserProfileStore())
    return ToolExecutor(ctx=ctx, timeout=0.05)


@pytest.mark.asyncio
async def test_execute_success(executor):
    result = await executor.execute("double", {"value": 21})
    assert result.ok is True
    assert result.output == 42


@pytest.mark.asyncio
async def test_execute_not_found(executor):
    result = await executor.execute("no_such_tool", {})
    assert result.ok is False
    assert "not found" in result.error.lower()


@pytest.mark.asyncio
async def test_execute_validation_error_normalized(executor):
    result = await executor.execute("double", {"value": "abc"})
    assert result.ok is False
    assert result.error


@pytest.mark.asyncio
async def test_execute_timeout(executor):
    result = await executor.execute("slow", {"value": 1})
    assert result.ok is False
    assert "timed out" in result.error.lower()
```

- [ ] **Step 2: 跑测试确认失败**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_executor.py -v
```
Expected: FAIL（`ToolExecutor` 不存在 / 旧 `execute_tool` 签名不符）。

- [ ] **Step 3: 整文件重写 `src/executor/tool_executor.py`**

```python
import asyncio
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from filesystem.local import LocalFileSystem
from memory.user_profile import UserProfileStore
from tools.base import Tool
from tools.context import ToolContext
from tools.errors import ToolTimeoutError, ToolValidationError
from tools.registry import get_tools
from tools.result import ToolResult

DEFAULT_TIMEOUT = 60.0


class ToolExecutor:
    """工具唯一执行通道：查找 → 校验 → 超时 → 执行 → 异常归一。"""

    def __init__(
        self,
        tools: Optional[List[Tool]] = None,
        ctx: Optional[ToolContext] = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        tool_list = tools if tools is not None else get_tools()
        self._tools: Dict[str, Tool] = {t.name: t for t in tool_list}
        self._ctx = ctx or ToolContext(
            filesystem=LocalFileSystem(), user_profile=UserProfileStore()
        )
        self._timeout = timeout

    async def execute(self, name: str, arguments: Dict[str, Any]) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult.failure(
                f"Tool not found: {name}", error_type="ToolNotFoundError"
            )

        try:
            try:
                params = tool.Params.model_validate(arguments)
            except ValidationError as exc:
                raise ToolValidationError(str(exc)) from exc

            # 权限钩子（预留）：此处在执行前做权限判定
            return await asyncio.wait_for(
                tool.aexecute(params, ctx=self._ctx), timeout=self._timeout
            )
        except asyncio.TimeoutError:
            return tool.handle_error(
                ToolTimeoutError(f"Tool {name} timed out after {self._timeout}s")
            )
        except Exception as exc:  # noqa: BLE001 - 统一归一为 ToolResult
            return tool.handle_error(exc)
```

- [ ] **Step 4: 跑测试确认通过**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_tool_executor.py -v
```
Expected: 4 passed。

- [ ] **Step 5: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/src/executor/tool_executor.py app/engine/tests/test_tool_executor.py && git commit -m "feat(executor): 新增 ToolExecutor 统一执行器"
```

---

## Task 8: Agent 接入新体系

**Files:**
- Modify: `app/engine/src/agent/agent.py:1-132`
- Modify: `app/engine/tests/test_agent_modular.py`

- [ ] **Step 1: 改写失败测试 `tests/test_agent_modular.py`**

整文件替换为：

```python
import os
import sys
from typing import Any, Dict, List, Optional

import pytest
from pydantic import BaseModel

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from agent.agent import Agent
from tools.decorator import tool
from tools.registry import get


class WeatherParams(BaseModel):
    city: str


@tool
def get_weather(params: WeatherParams) -> dict:
    """Get weather"""
    return {"city": params.city, "weather": "sunny"}


class MockLLM:
    def __init__(self):
        self.call_count = 0
        self.responses: List[Dict[str, Any]] = []

    async def call(self, messages: List[Dict], tools_schema: List[Dict]) -> Dict:
        self.call_count += 1
        if self.responses:
            return self.responses.pop(0)
        return {"role": "assistant", "content": "Mock response"}


@pytest.fixture
def mock_llm(monkeypatch):
    mock = MockLLM()

    async def mock_call(messages, tools_schema):
        return await mock.call(messages, tools_schema)

    monkeypatch.setattr("agent.agent.call_model_async", mock_call)
    return mock


class MemoryCheckPointer:
    def __init__(self):
        self.storage: Dict[str, Any] = {}

    def save(self, thread_id: str, state: Dict[str, Any]) -> None:
        self.storage[thread_id] = state

    def load(self, thread_id: str) -> Optional[Dict[str, Any]]:
        return self.storage.get(thread_id)


@pytest.mark.asyncio
async def test_agent_full_flow(mock_llm):
    weather_tool = get("get_weather")
    cp = MemoryCheckPointer()
    agent = Agent(tools=[weather_tool], checkpointer=cp, thread_id="test_thread")

    mock_llm.responses = [
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "get_weather",
                        "arguments": '{"city": "Beijing"}',
                    },
                }
            ],
        },
        {"role": "assistant", "content": "The weather in Beijing is sunny."},
    ]

    result = await agent.invoke("What is the weather in Beijing?")

    assert result == "The weather in Beijing is sunny."
    assert mock_llm.call_count == 2

    state = cp.load("test_thread")
    assert state is not None
    assert any(msg["role"] == "tool" for msg in state["context"])


@pytest.mark.asyncio
async def test_agent_persistence_restore(mock_llm):
    cp = MemoryCheckPointer()
    cp.save(
        "restore_thread",
        {
            "context": [{"role": "user", "content": "Previous message"}],
            "checkPoint": {"key": "val"},
        },
    )

    agent = Agent(tools=[], checkpointer=cp, thread_id="restore_thread")
    mock_llm.responses = [{"role": "assistant", "content": "Response after restore"}]

    await agent.invoke("New message")

    assert agent.context[0]["content"] == "Previous message"
    assert agent.context[1]["content"] == "New message"


def test_build_schemas_uses_pydantic():
    agent = Agent(tools=[get("get_weather")])
    schema = agent.build_schemas()[0]
    assert schema["function"]["name"] == "get_weather"
    assert schema["function"]["parameters"]["properties"]["city"]["type"] == "string"
```

- [ ] **Step 2: 跑测试确认失败**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_agent_modular.py -v
```
Expected: FAIL（agent 仍读 `t.parameters`，且执行走旧 `tool(**args)`）。

- [ ] **Step 3: 修改 `src/agent/agent.py`**

修改导入（第 1-10 行区域），把：
```python
from tools.base import Tool
from llm.client import call_model_async
from memory.user_profile import UserProfileStore, compose_system_prompt
```
改为：
```python
from tools.base import Tool
from executor.tool_executor import ToolExecutor
from llm.client import call_model_async
from memory.user_profile import UserProfileStore, compose_system_prompt
```

在 dataclass 字段区（`checkPoint` 之后）新增字段：
```python
    executor: Optional[ToolExecutor] = None
```

把 `build_schemas` 方法体改为：
```python
    def build_schemas(self) -> List[Dict[str, Any]]:
        """构建工具的 JSON Schema 列表"""
        return [t.to_openai_schema() for t in self.tools]
```

把 `invoke` 中工具执行的整段（原第 108-132 行 `for tool_call in tool_calls:` 到结尾）替换为：
```python
            # 4. 执行工具调用
            executor = self.executor or ToolExecutor(tools=self.tools)
            for tool_call in tool_calls:
                t_name = tool_call["function"]["name"]
                t_args_str = tool_call["function"]["arguments"]
                t_args = json.loads(t_args_str)

                await emit(
                    AgentEvent.TOOL_START, {"tool_name": t_name, "arguments": t_args}
                )

                result = await executor.execute(t_name, t_args)

                await emit(
                    AgentEvent.TOOL_END,
                    {"tool_name": t_name, "output": result.model_dump()},
                )

                self.context.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call["id"],
                        "content": json.dumps(result.model_dump(), ensure_ascii=False),
                    }
                )
```

> 注意：`while True:` 循环必须在 `for` 结束后继续下一轮（保持原有缩进层级不变）；替换后不要漏掉循环结构。

- [ ] **Step 4: 跑测试确认通过**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests/test_agent_modular.py -v
```
Expected: 3 passed。

- [ ] **Step 5: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/src/agent/agent.py app/engine/tests/test_agent_modular.py && git commit -m "refactor(agent): 工具 schema 与执行统一接入新 Tool 体系"
```

---

## Task 9: 迁移 API / 入口 / 公共导出，删除旧文件

**Files:**
- Modify: `app/engine/src/tools/__init__.py`（整文件重写）
- Modify: `app/api/main.py:23-55`
- Modify: `app/engine/main.py:12-30`
- Delete: `app/engine/src/tools/wrapper.py`、`app/engine/src/tools/schemas.py`

- [ ] **Step 1: 整文件重写 `src/tools/__init__.py`**

```python
from .base import Tool
from .context import ErrorHandler, Interrupt, PlaceholderInterrupt, ToolContext
from .decorator import FunctionTool, tool
from .errors import (
    ToolError,
    ToolExecutionError,
    ToolNotFoundError,
    ToolTimeoutError,
    ToolValidationError,
)
from .registry import get, get_tools, register, reset
from .result import ToolResult

__all__ = [
    "Tool",
    "ToolResult",
    "ToolError",
    "ToolValidationError",
    "ToolExecutionError",
    "ToolTimeoutError",
    "ToolNotFoundError",
    "ToolContext",
    "Interrupt",
    "ErrorHandler",
    "PlaceholderInterrupt",
    "tool",
    "FunctionTool",
    "get",
    "get_tools",
    "register",
    "reset",
]
```

- [ ] **Step 2: 删除旧文件**

Run:
```bash
cd /Users/lkz/练习/test-agent && git rm app/engine/src/tools/wrapper.py app/engine/src/tools/schemas.py
```
Expected: 两个文件被删除并暂存。

- [ ] **Step 3: 修改 `app/api/main.py`**

把第 23-25 行：
```python
from agent.agent import Agent, AgentEvent
from tools.registry import TOOLS
from tools.wrapper import FunctionTool
```
改为：
```python
from agent.agent import Agent, AgentEvent
from tools.registry import get_tools
```

把第 46-55 行组装工具：
```python
# 组装工具
agent_tools = [
    FunctionTool(
        func=t["function"],
        name=name,
        description=t["description"],
        parameters=t["parameters"]
    )
    for name, t in TOOLS.items()
]
```
改为：
```python
# 组装工具（单一入口，@tool 已自注册）
agent_tools = get_tools()
```

- [ ] **Step 4: 修改 `app/engine/main.py`**

把第 12-14 行：
```python
from agent.agent import Agent
from tools.wrapper import FunctionTool
from tools.registry import TOOLS
```
改为：
```python
from agent.agent import Agent
from tools.registry import get_tools
```

把第 18-26 行的工具构造：
```python
        # 1. 初始化工具 (使用包装器将同步函数转换为异步协议)
        agent_tools = []
        for name, tool_info in TOOLS.items():
            agent_tools.append(FunctionTool(
                func=tool_info["function"],
                name=name,
                description=tool_info["description"],
                parameters=tool_info["parameters"]
            ))

        
            # 2. 实例化 Agent
```
改为：
```python
        # 1. 初始化工具（单一入口）
        agent_tools = get_tools()

        # 2. 实例化 Agent
```

- [ ] **Step 5: 验证导入无残留旧 API**

Run:
```bash
cd /Users/lkz/练习/test-agent && grep -rn "FunctionTool\|tools.wrapper\|tools.schemas\|from tools.registry import TOOLS\|build_tool_schemas" app/api app/engine/main.py app/engine/src app/engine/tests
```
Expected: 无输出（除 `tools/decorator.py` 内 `FunctionTool` 定义与 `tools/__init__.py` 导出外，不应有其它引用）。
> 若仍有 `tests/` 命中，属 Task 10 待改范围，可接受。

- [ ] **Step 6: 验证 engine 与 api 可导入**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run python -c "from tools import get_tools; print(sorted(t.name for t in get_tools()))"
```
Expected: 打印 `['edit_file', 'glob_files', 'grep_text', 'list_dir', 'read_file', 'read_user_profile', 'update_user_profile', 'web_search', 'write_file']`。

- [ ] **Step 7: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/src/tools/__init__.py app/api/main.py app/engine/main.py && git commit -m "refactor(tools): 迁移 API/入口到 get_tools 并删除旧 wrapper/schemas"
```

---

## Task 10: 重写剩余测试 + 打包配置

**Files:**
- Modify: `app/engine/tests/test_filesystem_tools.py`
- Modify: `app/engine/tests/test_user_profile.py`
- Modify: `app/engine/pyproject.toml`

- [ ] **Step 1: 改写 `tests/test_filesystem_tools.py`**

把第 9-11 行导入：
```python
from filesystem.local import LocalFileSystem
from tools.registry import TOOLS
from tools.wrapper import FunctionTool
```
改为：
```python
from executor.tool_executor import ToolExecutor
from filesystem.local import LocalFileSystem
from memory.user_profile import UserProfileStore
from tools.context import ToolContext
from tools.registry import get_tools
```

把第 61-91 行的 `test_filesystem_tools_are_registered_and_callable` 整个函数替换为：
```python
@pytest.mark.asyncio
async def test_filesystem_tools_are_registered_and_callable(tmp_path: Path):
    executor = ToolExecutor(
        ctx=ToolContext(filesystem=LocalFileSystem(), user_profile=UserProfileStore())
    )
    file_path = tmp_path / "agent.txt"

    write_result = await executor.execute(
        "write_file", {"path": str(file_path), "content": "tool content"}
    )
    assert write_result.ok is True

    read_result = await executor.execute("read_file", {"path": str(file_path)})
    assert read_result.ok is True
    assert read_result.output == "tool content"

    names = {t.name for t in get_tools()}
    for tool_name in [
        "list_dir",
        "glob_files",
        "grep_text",
        "read_file",
        "write_file",
        "edit_file",
    ]:
        assert tool_name in names
```

（前两个测试 `test_local_filesystem_reads_writes_edits_lists_globs_and_greps`、`test_local_filesystem_requires_absolute_paths` 保持不变。）

- [ ] **Step 2: 改写 `tests/test_user_profile.py` 的注册表相关部分**

把第 35-48 行：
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
替换为：
```python
from executor.tool_executor import ToolExecutor
from filesystem.local import LocalFileSystem
from tools.context import ToolContext
from tools.registry import get_tools


@pytest.mark.asyncio
async def test_user_profile_tools_are_registered_and_callable(tmp_path: Path):
    store = UserProfileStore(path=tmp_path / "user_profile.md")
    executor = ToolExecutor(
        ctx=ToolContext(filesystem=LocalFileSystem(), user_profile=store)
    )

    names = {t.name for t in get_tools()}
    assert {"read_user_profile", "update_user_profile"} <= names

    write_result = await executor.execute("update_user_profile", {"content": "画像A"})
    assert write_result.ok is True

    read_result = await executor.execute("read_user_profile", {})
    assert read_result.ok is True
    assert read_result.output == "画像A"
```

> 注意：文件底部的 `import pytest`（第 51 行）已存在，无需重复；`UserProfileStore` 已在第 7 行导入。

- [ ] **Step 3: 更新 `pyproject.toml` 打包列表**

把：
```toml
packages = ["agent", "tools", "llm", "filesystem", "config", "executor", "memory"]
```
改为：
```toml
packages = ["agent", "tools", "tools.builtin", "llm", "filesystem", "config", "executor", "memory"]
```

- [ ] **Step 4: 跑全量测试**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests -v
```
Expected: 全部 passed（含新增 5 个测试文件 + 3 个改写测试文件）。

- [ ] **Step 5: Commit**

```bash
cd /Users/lkz/练习/test-agent && git add app/engine/tests/test_filesystem_tools.py app/engine/tests/test_user_profile.py app/engine/pyproject.toml && git commit -m "test(tools): 迁移剩余测试到新 Tool API 并更新打包配置"
```

---

## 收尾核对（全部 Task 完成后）

- [ ] **Spec 覆盖自检**
  - 契约层 `Tool(ABC, Generic[P])` + execute/aexecute 桥接 → Task 3 ✅
  - pydantic 入参 + 自动 schema → Task 3/5 ✅
  - `ToolResult` + 异常层级 + 可重载 `handle_error` → Task 2/3 ✅
  - `@tool` 函数式（函数名/docstring/首参模型/关键字注入） → Task 5 ✅
  - 自注册 + `get_tools()` 单一入口（无手写注册） → Task 4/6 ✅
  - `ToolExecutor` 唯一执行通道（校验/超时/预留权限钩子/归一） → Task 7 ✅
  - interrupt 协议 + 占位 → Task 2 ✅
  - 工具拆分为独立文件、删除 get_user → Task 6 ✅
  - 迁移 api/engine main/agent/测试 → Task 8/9/10 ✅

- [ ] **全量回归**

Run:
```bash
cd /Users/lkz/练习/test-agent/app/engine && uv run pytest tests -v
```
Expected: 全部 passed。

- [ ] **无残留旧引用**

Run:
```bash
cd /Users/lkz/练习/test-agent && grep -rn "tools.wrapper\|tools.schemas\|import TOOLS\|build_tool_schemas" app
```
Expected: 无输出。
