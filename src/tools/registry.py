def get_user(user_id: int):
    return {
        "user_id": user_id,
        "name": "Tom",
        "age": 18
    }


TOOLS = {
    "get_user": {
        "function": get_user,
        "description": "根据用户ID查询用户信息",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "integer"}
            },
            "required": ["user_id"]
        }
    }
}
