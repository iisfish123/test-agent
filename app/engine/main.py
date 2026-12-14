import sys
import os
import asyncio
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 确保 src 目录在 path 中
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from agent.agent import Agent
from tools.wrapper import FunctionTool
from tools.registry import TOOLS

async def main():
    try:
        # 1. 初始化工具 (使用包装器将同步函数转换为异步协议)
        agent_tools = []
        for name, tool_info in TOOLS.items():
            agent_tools.append(FunctionTool(
                func=tool_info["function"],
                name=name,
                description=tool_info["description"],
                parameters=tool_info["parameters"]
            ))

        
            # 2. 实例化 Agent
        agent = Agent(tools=agent_tools)
        while True:
            # 3. 测试查询
            user_query = input("用户提问: ")
            
            # 4. 调用 invoke 方法 (异步)
            answer = await agent.invoke(user_query)
            print(f"Agent 回复: {answer}")
        
    except Exception as e:
        print(f"运行出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
