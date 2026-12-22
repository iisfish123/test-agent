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
