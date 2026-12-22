from typing import Dict, List

from .base import Tool
from .errors import ToolNotFoundError

_REGISTRY: Dict[str, Tool] = {}
_BUILTIN_TOOLS: Dict[str, Tool] = {}
_builtins_loaded = False


def register(tool_obj: Tool) -> None:
    """登记一个工具（同名覆盖；builtin 首载时会覆盖此前的同名注册）。"""
    _REGISTRY[tool_obj.name] = tool_obj


def get(name: str) -> Tool:
    """按名取工具（会确保 builtin 已加载）；不存在抛 ToolNotFoundError。"""
    _load_builtins()
    tool = _REGISTRY.get(name)
    if tool is None:
        raise ToolNotFoundError(f"Tool not found: {name}")
    return tool


def all_tools() -> List[Tool]:
    """返回当前注册表内的全部工具（不触发 builtin 加载）。"""
    return list(_REGISTRY.values())


def get_tools() -> List[Tool]:
    """唯一入口：确保 builtin 已加载后返回全部工具。"""
    _load_builtins()
    return all_tools()


def reset() -> None:
    """清空注册表并恢复为仅含已加载的 builtin 工具（仅供单测使用）。"""
    _REGISTRY.clear()
    _REGISTRY.update(_BUILTIN_TOOLS)


def _load_builtins() -> None:
    global _builtins_loaded
    if _builtins_loaded:
        return
    already = set(_REGISTRY)
    # 导入 builtin 包会触发各工具模块的 @tool 自注册
    from . import builtin  # noqa: F401

    # 记录本次加载新注册进来的工具，作为 builtin 快照供 reset() 恢复
    for name, tool in _REGISTRY.items():
        if name not in already:
            _BUILTIN_TOOLS[name] = tool
    _builtins_loaded = True
