from typing import Any, Optional

from pydantic import BaseModel, Field


class ToolResult(BaseModel):
    """工具执行结果的统一契约。"""

    ok: bool
    output: Any = None
    error: Optional[str] = None
    meta: dict = Field(default_factory=dict)

    @classmethod
    def success(cls, output: Any = None, **meta: Any) -> "ToolResult":
        return cls(ok=True, output=output, meta=meta)

    @classmethod
    def failure(cls, error: str, **meta: Any) -> "ToolResult":
        return cls(ok=False, error=error, meta=meta)
