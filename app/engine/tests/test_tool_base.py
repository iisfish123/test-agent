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


def test_async_tool_sync_execute_bridge(ctx):
    result = AsyncEchoTool().execute(EchoParams(text="hi"), ctx=ctx)
    assert result.ok is True
    assert result.output == "HI"


@pytest.mark.asyncio
async def test_execute_inside_running_loop_raises(ctx):
    with pytest.raises(RuntimeError, match="aexecute"):
        AsyncEchoTool().execute(EchoParams(text="hi"), ctx=ctx)


def test_subclass_must_implement_a_side():
    with pytest.raises(TypeError):

        class NeitherTool(Tool[EchoParams]):
            name = "neither"
            description = "什么都不实现"
            Params = EchoParams
