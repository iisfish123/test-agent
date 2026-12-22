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

    async def aexecute(self, params: P, *, ctx: ToolContext) -> ToolResult:
        # 默认桥接到同步实现，避免阻塞事件循环
        return await asyncio.to_thread(lambda: self.execute(params, ctx=ctx))

    def execute(self, params: P, *, ctx: ToolContext) -> ToolResult:
        # 默认桥接到异步实现
        return asyncio.run(self.aexecute(params, ctx=ctx))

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
