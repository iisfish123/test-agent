from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class WriteFileParams(BaseModel):
    path: str = Field(..., description="要写入的文件绝对路径")
    content: str = Field(..., description="完整文件内容")


@tool
def write_file(params: WriteFileParams, *, ctx: ToolContext) -> dict:
    """写入文本文件，会覆盖已有内容并自动创建父目录。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.write_file(params.path, params.content)
