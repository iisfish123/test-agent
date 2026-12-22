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

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        overrides_sync = cls.execute is not Tool.execute
        overrides_async = cls.aexecute is not Tool.aexecute
        if not overrides_sync and not overrides_async:
            raise TypeError(f"{cls.__name__} 必须至少实现 execute 或 aexecute 之一")

    async def aexecute(self, params: P, *, ctx: ToolContext) -> ToolResult:
        # 默认桥接到同步实现，避免阻塞事件循环
        return await asyncio.to_thread(self.execute, params, ctx=ctx)

    def execute(self, params: P, *, ctx: ToolContext) -> ToolResult:
        # 默认桥接到异步实现；仅在“无运行中事件循环”的同步上下文可用
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.aexecute(params, ctx=ctx))
        raise RuntimeError(
            "在运行中的事件循环里不能调用同步 execute，请改用 aexecute"
        )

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
