from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class GrepTextParams(BaseModel):
    pattern: str = Field(..., description="要搜索的正则表达式")
    path: str = Field(..., description="要搜索的文件或目录绝对路径")


@tool
def grep_text(params: GrepTextParams, *, ctx: ToolContext) -> list:
    """在文件或目录中用正则表达式搜索文本。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.grep_text(params.pattern, params.path)
