from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class EditFileParams(BaseModel):
    path: str = Field(..., description="要编辑的文件绝对路径")
    old_text: str = Field(..., description="要被替换的原文片段，不能为空")
    new_text: str = Field(..., description="替换后的新文本")
    replace_all: bool = Field(False, description="是否替换所有匹配项，默认 false")


@tool
def edit_file(params: EditFileParams, *, ctx: ToolContext) -> dict:
    """编辑文本文件，将 old_text 替换为 new_text。默认只替换第一次出现；path 必须是绝对路径。"""
    return ctx.filesystem.edit_file(
        params.path, params.old_text, params.new_text, params.replace_all
    )
