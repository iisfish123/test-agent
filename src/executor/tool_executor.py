from ..tools.registry import TOOLS

def execute_tool(name: str, arguments: dict):
    """
    执行指定的工具。
    
    Args:
        name: 工具名称
        arguments: 工具参数字典
        
    Returns:
        工具执行结果
    """
    if name not in TOOLS:
        raise ValueError(f"Unknown tool: {name}")

    # 生产环境应在这里做参数 Schema 校验、
    # 权限检查、调用次数限制和审计。
    func = TOOLS[name]["function"]

    return func(**arguments)
