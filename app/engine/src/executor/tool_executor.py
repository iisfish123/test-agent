import asyncio
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from filesystem.local import LocalFileSystem
from memory.user_profile import UserProfileStore
from tools.base import Tool
from tools.context import ToolContext
from tools.errors import ToolNotFoundError, ToolTimeoutError, ToolValidationError
from tools.registry import get_tools
from tools.result import ToolResult

DEFAULT_TIMEOUT = 60.0


class ToolExecutor:
    """工具唯一执行通道：查找 → 校验 → 超时 → 执行 → 异常归一。"""

    def __init__(
        self,
        tools: Optional[List[Tool]] = None,
        ctx: Optional[ToolContext] = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        tool_list = tools if tools is not None else get_tools()
        self._tools: Dict[str, Tool] = {t.name: t for t in tool_list}
        self._ctx = ctx or ToolContext(
            filesystem=LocalFileSystem(), user_profile=UserProfileStore()
        )
        self._timeout = timeout

    async def execute(self, name: str, arguments: Dict[str, Any]) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult.failure(
                f"Tool not found: {name}", error_type=ToolNotFoundError.__name__
            )

        try:
            try:
                params = tool.Params.model_validate(arguments)
            except ValidationError as exc:
                raise ToolValidationError(str(exc)) from exc

            # 权限钩子（预留）：此处在执行前做权限判定
            return await asyncio.wait_for(
                tool.aexecute(params, ctx=self._ctx), timeout=self._timeout
            )
        except asyncio.TimeoutError:
            return tool.handle_error(
                ToolTimeoutError(f"Tool {name} timed out after {self._timeout}s")
            )
        except Exception as exc:  # noqa: BLE001 - 统一归一为 ToolResult
            return tool.handle_error(exc)
