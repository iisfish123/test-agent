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
