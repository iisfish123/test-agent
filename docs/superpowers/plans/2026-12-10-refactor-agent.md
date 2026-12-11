# Agent 重构实施计划

> **对于 Agent 开发者：** 必须使用子任务驱动开发 (推荐) 或 执行计划 技能按任务逐步实施。步骤使用复选框 (`- [ ]`) 语法进行跟踪。

**目标：** 将 `main.py` 重构为 `src/` 目录下的模块化结构，遵循 SOLID 原则，并将硬编码配置提取到 `.env` 文件中。

**架构设计：** 将 Agent 拆分为配置管理、工具注册、工具执行、LLM 交互和 Agent 循环五个独立模块。使用 `python-dotenv` 管理配置，使用 `uv` 管理项目依赖。

**技术栈：** Python, `uv`, `requests`, `python-dotenv`

---

### 任务 1：初始化项目与配置管理

**涉及文件：**
- 新建：`pyproject.toml` (通过 `uv init`)
- 新建：`.env`
- 新建：`.gitignore`
- 新建：`src/config/config.py`

- [ ] **步骤 1：初始化 uv 项目**
运行命令：`cd /Users/lkz/练习/test-agent && uv init --name test-agent`
- [ ] **步骤 2：添加依赖**
运行命令：`uv add requests python-dotenv`
- [ ] **步骤 3：创建 .env 文件**
写入内容：
```env
DEEPSEEK_API_KEY=your_api_key_here
DEEPSEEK_API_BASE=https://api.deepseek.com
```
- [ ] **步骤 4：创建 .gitignore**
写入内容：
```text
.venv/
.env
__pycache__/
*.pyc
```
- [ ] **步骤 5：实现配置加载器**
文件路径：`src/config/config.py`
```python
import os
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

class Config:
    API_KEY = os.getenv("DEEPSEEK_API_KEY")
    API_BASE = os.getenv("DEEPSEEK_API_BASE", "https://api.deepseek.com")

    @classmethod
    def validate(cls):
        """校验必要配置是否存在"""
        if not cls.API_KEY:
            raise ValueError("未在环境变量中找到 DEEPSEEK_API_KEY")
```

---

### 任务 2：重构工具注册与 Schema 构建

**涉及文件：**
- 新建：`src/tools/registry.py`
- 新建：`src/tools/schemas.py`

- [ ] **步骤 1：实现工具注册表**
文件路径：`src/tools/registry.py`
```python
def get_user(user_id: int):
    """根据用户 ID 查询用户信息"""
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
```
- [ ] **步骤 2：实现 Schema 构建器**
文件路径：`src/tools/schemas.py`
```python
from .registry import TOOLS

def build_tool_schemas():
    """将注册的工具转换为模型可识别的 JSON Schema"""
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": tool["description"],
                "parameters": tool["parameters"]
            }
        }
        for name, tool in TOOLS.items()
    ]
```

---

### 任务 3：重构工具执行器

**涉及文件：**
- 新建：`src/executor/tool_executor.py`

- [ ] **步骤 1：实现工具执行逻辑**
文件路径：`src/executor/tool_executor.py`
```python
from ..tools.registry import TOOLS

def execute_tool(name: str, arguments: dict):
    """根据工具名称和参数执行对应的函数"""
    if name not in TOOLS:
        raise ValueError(f"未知的工具: {name}")

    func = TOOLS[name]["function"]
    return func(**arguments)
```

---

### 任务 4：重构 LLM 客户端

**涉及文件：**
- 新建：`src/llm/client.py`

- [ ] **步骤 1：实现模型调用逻辑**
文件路径：`src/llm/client.py`
```python
import requests
from ..config.config import Config
from ..tools.schemas import build_tool_schemas

def call_model(messages: list):
    """调用 DeepSeek 模型接口"""
    Config.validate()
    
    response = requests.post(
        f"{Config.API_BASE}/chat/completions",
        headers={
            "Authorization": f"Bearer {Config.API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": "deepseek-chat",
            "messages": messages,
            "tools": build_tool_schemas(),
            "tool_choice": "auto"
        },
        timeout=30
    )

    response.raise_for_status()
    return response.json()["choices"][0]["message"]
```

---

### 任务 5：重构 Agent 核心循环

**涉及文件：**
- 新建：`src/agent/agent.py`

- [ ] **步骤 1：实现 Agent 循环逻辑**
文件路径：`src/agent/agent.py`
```python
import json
from ..llm.client import call_model
from ..executor.tool_executor import execute_tool

def run_agent(user_input: str):
    """运行 Agent 循环，处理用户输入并执行必要的工具调用"""
    messages = [
        {
            "role": "system",
            "content": "你是一个智能助手，可以使用工具查询用户信息。"
        },
        {
            "role": "user",
            "content": user_input
        }
    ]

    max_steps = 10

    for _ in range(max_steps):
        # 1. 调用 LLM
        ai_message = call_model(messages)
        messages.append(ai_message)

        # 2. 检查工具调用
        tool_calls = ai_message.get("tool_calls", [])
        if not tool_calls:
            return ai_message.get("content")

        # 3. 执行工具
        for tool_call in tool_calls:
            tool_name = tool_call["function"]["name"]
            tool_args = json.loads(tool_call["function"]["arguments"])

            try:
                result = execute_tool(tool_name, tool_args)
                content = json.dumps(result, ensure_ascii=False)
            except Exception as e:
                content = json.dumps({"error": str(e)}, ensure_ascii=False)

            # 4. 回传工具结果
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "content": content
            })

    raise RuntimeError("Agent 运行步骤超过限制")
```

---

### 任务 6：完成入口文件与目录整理

**涉及文件：**
- 修改：`main.py`
- 新建：各目录下的 `__init__.py`

- [ ] **步骤 1：创建 __init__.py 文件以支持模块导入**
运行命令：`touch src/__init__.py src/config/__init__.py src/tools/__init__.py src/executor/__init__.py src/llm/__init__.py src/agent/__init__.py`
- [ ] **步骤 2：重写入口文件**
文件路径：`main.py`
```python
import sys
import os

# 将 src 目录添加到模块搜索路径中
sys.path.append(os.path.join(os.path.dirname(__file__), "src"))

from agent.agent import run_agent

if __name__ == "__main__":
    try:
        # 测试查询
        user_query = "查询用户10086的信息"
        print(f"用户提问: {user_query}")
        
        answer = run_agent(user_query)
        print(f"Agent 回复: {answer}")
    except Exception as e:
        print(f"运行出错: {e}")
```
- [ ] **步骤 3：验证重构结果**
运行命令：`uv run main.py`
