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
