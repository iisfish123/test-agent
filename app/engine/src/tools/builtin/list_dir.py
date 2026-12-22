from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class ListDirParams(BaseModel):
    path: str = Field(..., description="要列出的目录绝对路径")


@tool
def list_dir(params: ListDirParams, *, ctx: ToolContext) -> list:
    """列出指定目录下的文件和子目录。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。"""
    return ctx.filesystem.list_dir(params.path)
