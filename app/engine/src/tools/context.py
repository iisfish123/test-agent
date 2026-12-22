from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from filesystem.base import FileSystem
from memory.user_profile import UserProfileStore

from .result import ToolResult


@runtime_checkable
class Interrupt(Protocol):
    """人机协同接口（事件通知形态，本期为占位）。"""

    async def confirm(self, prompt: str) -> bool: ...

    async def select(self, prompt: str, options: list[str]) -> list[str]: ...

    async def finish_and_ask(self, question: str) -> None: ...


class PlaceholderInterrupt:
    """占位实现：调用即抛未接入。"""

    async def confirm(self, prompt: str) -> bool:
        raise NotImplementedError("interrupt 尚未接入")

    async def select(self, prompt: str, options: list[str]) -> list[str]:
        raise NotImplementedError("interrupt 尚未接入")

    async def finish_and_ask(self, question: str) -> None:
        raise NotImplementedError("interrupt 尚未接入")


@runtime_checkable
class ErrorHandler(Protocol):
    """工具内部可手动调用的异常处理器。"""

    def __call__(self, exc: Exception) -> ToolResult: ...


@dataclass
class ToolContext:
    """工具运行上下文：承载依赖与线程信息。"""

    filesystem: FileSystem
    user_profile: UserProfileStore
    thread_id: str = "default"
    interrupt: Interrupt = field(default_factory=PlaceholderInterrupt)
