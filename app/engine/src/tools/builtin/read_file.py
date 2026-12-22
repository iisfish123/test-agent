from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class ReadFileParams(BaseModel):
    path: str = Field(..., description="要读取的文件绝对路径")


@tool
def read_file(params: ReadFileParams, *, ctx: ToolContext) -> str:
    """读取文本文件内容。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.read_file(params.path)
