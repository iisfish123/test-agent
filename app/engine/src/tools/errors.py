class ToolError(Exception):
    """工具相关异常基类。"""


class ToolValidationError(ToolError):
    """工具入参校验失败。"""


class ToolExecutionError(ToolError):
    """工具执行期错误。"""


class ToolTimeoutError(ToolError):
    """工具执行超时。"""


class ToolNotFoundError(ToolError):
    """注册表中找不到工具。"""
