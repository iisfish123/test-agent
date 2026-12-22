from typing import Optional

from pydantic import BaseModel

from tools.context import ToolContext
from tools.decorator import tool


class ReadUserProfileParams(BaseModel):
    pass


@tool
def read_user_profile(params: ReadUserProfileParams, *, ctx: ToolContext) -> Optional[str]:
    """读取用户长期画像（memory/user_profile.md）。当需要了解用户偏好、背景或历史约定时调用。"""
    return ctx.user_profile.read()
