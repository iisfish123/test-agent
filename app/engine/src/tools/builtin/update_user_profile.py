from pydantic import BaseModel, Field

from tools.context import ToolContext
from tools.decorator import tool


class UpdateUserProfileParams(BaseModel):
    content: str = Field(..., description="完整的用户画像 Markdown 内容")


@tool
def update_user_profile(params: UpdateUserProfileParams, *, ctx: ToolContext) -> dict:
    """覆盖写入用户长期画像（memory/user_profile.md）。当用户表达了值得长期记住的偏好/背景/约定时调用，content 为完整的 Markdown 文本。"""
    return ctx.user_profile.write(params.content)
