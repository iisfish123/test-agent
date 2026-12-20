import httpx
from config.config import Config
from filesystem.local import LocalFileSystem
from memory.user_profile import UserProfileStore


filesystem = LocalFileSystem()
user_profile = UserProfileStore()

async def web_search(query: str, count: int = 5):
    """
    使用 DeepSeek Search API 进行实时联网搜索
    """
    Config.validate()
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.deepseek.com/v1/tools/search",
            headers={
                "Authorization": f"Bearer {Config.API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "query": query,
                "count": count,
                "need_content": True
            },
            timeout=30.0
        )
        response.raise_for_status()
        return response.json()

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
    },
    "web_search": {
        "function": web_search,
        "description": "联网搜索工具，返回搜索结果的摘要",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索关键词"
                },
                "count": {
                    "type": "integer",
                    "description": "返回结果数量",
                    "default": 5
                }
            },
            "required": ["query"]
        }
    },
    "read_user_profile": {
        "function": user_profile.read,
        "description": "读取用户长期画像（memory/user_profile.md）。当需要了解用户偏好、背景或历史约定时调用。",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    "update_user_profile": {
        "function": user_profile.write,
        "description": "覆盖写入用户长期画像（memory/user_profile.md）。当用户表达了值得长期记住的偏好/背景/约定时调用，content 为完整的 Markdown 文本。",
        "parameters": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "完整的用户画像 Markdown 内容"
                }
            },
            "required": ["content"]
        }
    },
    "list_dir": {
        "function": filesystem.list_dir,
        "description": "列出指定目录下的文件和子目录。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "要列出的目录绝对路径"
                }
            },
            "required": ["path"]
        }
    },
    "glob_files": {
        "function": filesystem.glob_files,
        "description": "按 glob 模式查找文件。pattern 必须是绝对路径 glob，例如 /path/to/project/**/*.py；如果用户没有提供绝对路径，请先追问。",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "绝对路径 glob 模式"
                }
            },
            "required": ["pattern"]
        }
    },
    "grep_text": {
        "function": filesystem.grep_text,
        "description": "在文件或目录中用正则表达式搜索文本。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "要搜索的正则表达式"
                },
                "path": {
                    "type": "string",
                    "description": "要搜索的文件或目录绝对路径"
                }
            },
            "required": ["pattern", "path"]
        }
    },
    "read_file": {
        "function": filesystem.read_file,
        "description": "读取文本文件内容。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "要读取的文件绝对路径"
                }
            },
            "required": ["path"]
        }
    },
    "write_file": {
        "function": filesystem.write_file,
        "description": "写入文本文件，会覆盖已有内容并自动创建父目录。path 必须是绝对路径；如果用户没有提供绝对路径，请先追问。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "要写入的文件绝对路径"
                },
                "content": {
                    "type": "string",
                    "description": "完整文件内容"
                }
            },
            "required": ["path", "content"]
        }
    },
    "edit_file": {
        "function": filesystem.edit_file,
        "description": "编辑文本文件，将 old_text 替换为 new_text。默认只替换第一次出现；path 必须是绝对路径。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "要编辑的文件绝对路径"
                },
                "old_text": {
                    "type": "string",
                    "description": "要被替换的原文片段，不能为空"
                },
                "new_text": {
                    "type": "string",
                    "description": "替换后的新文本"
                },
                "replace_all": {
                    "type": "boolean",
                    "description": "是否替换所有匹配项，默认 false",
                    "default": False
                }
            },
            "required": ["path", "old_text", "new_text"]
        }
    }
}
