import os
import sys

import pytest
from pydantic import BaseModel

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from tools.base import Tool
from tools.errors import ToolNotFoundError
from tools.registry import all_tools, get, register, reset


class DummyParams(BaseModel):
    pass


class DummyTool(Tool[DummyParams]):
    name = "dummy"
    description = "dummy"
    Params = DummyParams

    def execute(self, params, *, ctx):
        from tools.result import ToolResult

        return ToolResult.success(None)


def test_register_then_get():
    dummy = DummyTool()
    register(dummy)
    assert get("dummy") is dummy
    assert dummy in all_tools()


def test_get_missing_raises():
    with pytest.raises(ToolNotFoundError):
        get("no_such_tool")


def test_reset_removes_registered_tools():
    dummy = DummyTool()
    register(dummy)
    assert "dummy" in {t.name for t in all_tools()}

    reset()
    assert "dummy" not in {t.name for t in all_tools()}
    with pytest.raises(ToolNotFoundError):
        get("dummy")
