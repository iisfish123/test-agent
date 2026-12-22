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
