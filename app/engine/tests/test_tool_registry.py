import os
import sys

import pytest
from pydantic import BaseModel

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from tools import registry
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


class SnapBuiltinTool(DummyTool):
    name = "snap_builtin"


class UserOnlyTool(DummyTool):
    name = "user_only"


@pytest.fixture(autouse=True)
def _isolate_registry():
    """本模块会调用 reset() 清空全局注册表；测试后恢复快照（并保证 builtin 仍在，builtin 为常驻工具），
    避免影响其它测试模块在导入期注册的工具。"""
    snapshot = dict(registry._REGISTRY)
    yield
    registry._REGISTRY.clear()
    registry._REGISTRY.update(snapshot)
    registry._REGISTRY.update(registry._BUILTIN_TOOLS)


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


def test_reset_restores_builtin_snapshot(monkeypatch):
    builtin_tool = SnapBuiltinTool()
    monkeypatch.setitem(registry._BUILTIN_TOOLS, builtin_tool.name, builtin_tool)

    register(UserOnlyTool())
    assert "user_only" in {t.name for t in all_tools()}

    reset()

    names = {t.name for t in all_tools()}
    assert builtin_tool.name in names
    assert "user_only" not in names
