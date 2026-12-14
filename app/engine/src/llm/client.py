import httpx
from typing import List, Dict
from ..config.config import Config

async def call_model_async(messages: List[Dict], tools_schema: List[Dict]) -> Dict:
    """
    异步调用大语言模型接口
    
    Args:
        messages: 消息列表，包含 role 和 content
        tools_schema: 工具的 JSON Schema 列表
        
    Returns:
        model_response: 模型返回的消息对象
    """
    # 校验配置
    Config.validate()

    print(f"Calling model with messages: {messages}")
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{Config.API_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {Config.API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "deepseek-flash",
                "thinking": {"type": "disabled"},
                "messages": messages,
                "tools": tools_schema,
                "tool_choice": "auto"
            },
            timeout=60.0
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]
