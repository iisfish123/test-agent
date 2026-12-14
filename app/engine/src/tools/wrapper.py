import asyncio
from typing import Callable, Any, Dict
from .base import Tool

class FunctionTool:
    def __init__(self, func: Callable, name: str, description: str, parameters: Dict):
        self.func = func
        self.name = name
        self.description = description
        self.parameters = parameters

    async def __call__(self, **kwargs) -> Any:
        if asyncio.iscoroutinefunction(self.func):
            return await self.func(**kwargs)
        return await asyncio.to_thread(self.func, **kwargs)
