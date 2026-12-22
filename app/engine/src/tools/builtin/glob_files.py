from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class GlobFilesParams(BaseModel):
    pattern: str = Field(
        ..., description="绝对路径 glob 模式，例如 /path/to/project/**/*.py"
    )


@tool
def glob_files(params: GlobFilesParams, *, ctx: ToolContext) -> list:
    """按 glob 模式查找文件。pattern 必须是绝对路径 glob；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.glob_files(params.pattern)
