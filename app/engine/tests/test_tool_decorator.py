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
