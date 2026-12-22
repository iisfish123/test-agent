import httpx
from pydantic import BaseModel, Field

from config.config import Config
from tools.decorator import tool


class WebSearchParams(BaseModel):
    query: str = Field(..., description="搜索关键词")
    count: int = Field(5, description="返回结果数量")


@tool
async def web_search(params: WebSearchParams) -> dict:
    """联网搜索工具，返回搜索结果的摘要。"""
    Config.validate()
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.deepseek.com/v1/tools/search",
            headers={
                "Authorization": f"Bearer {Config.API_KEY}",
                "Content-Type": "application/json",
            },
            json={"query": params.query, "count": params.count, "need_content": True},
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()
