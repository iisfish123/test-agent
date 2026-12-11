import pytest
import json
import asyncio
from typing import List, Dict, Any, Optional
from src.agent.agent import Agent
from src.agent.middleware import Middleware
from src.agent.persistence import CheckPointer
from src.tools.wrapper import FunctionTool

# Mock LLM client
class MockLLM:
    def __init__(self):
        self.call_count = 0
        self.responses = []

    async def call(self, messages: List[Dict], tools_schema: List[Dict]) -> Dict:
        self.call_count += 1
        if self.responses:
            return self.responses.pop(0)
        return {"role": "assistant", "content": "Mock response"}

@pytest.fixture
def mock_llm(monkeypatch):
    mock = MockLLM()
    async def mock_call(messages, tools_schema):
        return await mock.call(messages, tools_schema)
    monkeypatch.setattr("src.agent.agent.call_model_async", mock_call)
    return mock

# Mock Middleware
class LoggingMiddleware:
    def __init__(self):
        self.logs = []

    def on_agent_start(self, user_input: str) -> str:
        self.logs.append(f"start: {user_input}")
        return user_input

    def handle_llm_request(self, messages: List[Dict]) -> List[Dict]:
        self.logs.append(f"llm_req: {len(messages)} msgs")
        return messages

    def handle_llm_response(self, response: Dict) -> Dict:
        self.logs.append(f"llm_res: {response.get('content')}")
        return response

    def handle_tool_request(self, name: str, args: Dict) -> Dict:
        self.logs.append(f"tool_req: {name}")
        return args

    def on_agent_end(self, output: str) -> str:
        self.logs.append(f"end: {output}")
        return output

# Mock CheckPointer
class MemoryCheckPointer:
    def __init__(self):
        self.storage = {}

    def save(self, thread_id: str, state: Dict[str, Any]) -> None:
        self.storage[thread_id] = state

    def load(self, thread_id: str) -> Optional[Dict[str, Any]]:
        return self.storage.get(thread_id)

@pytest.mark.asyncio
async def test_agent_full_flow(mock_llm):
    # 1. Setup
    def get_weather(city: str):
        return {"city": city, "weather": "sunny"}

    weather_tool = FunctionTool(
        func=get_weather,
        name="get_weather",
        description="Get weather",
        parameters={
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"]
        }
    )

    mw = LoggingMiddleware()
    cp = MemoryCheckPointer()
    agent = Agent(
        tools=[weather_tool],
        middlewares=[mw],
        checkpointer=cp,
        thread_id="test_thread"
    )

    # Prepare mock responses
    mock_llm.responses = [
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [{
                "id": "call_1",
                "type": "function",
                "function": {"name": "get_weather", "arguments": '{"city": "Beijing"}'}
            }]
        },
        {
            "role": "assistant",
            "content": "The weather in Beijing is sunny."
        }
    ]

    # 2. Invoke
    result = await agent.invoke("What is the weather in Beijing?")

    # 3. Assertions
    assert result == "The weather in Beijing is sunny."
    assert mock_llm.call_count == 2
    
    # Check Middleware logs
    assert any(log.startswith("start:") for log in mw.logs)
    assert any(log.startswith("llm_req:") for log in mw.logs)
    assert any(log.startswith("tool_req: get_weather") for log in mw.logs)
    assert any(log.startswith("end:") for log in mw.logs)

    # Check Persistence
    state = cp.load("test_thread")
    assert state is not None
    assert len(state["context"]) > 0
    # Context should have: system, user, assistant(tool_call), tool(result), assistant(final)
    assert any(msg["role"] == "tool" for msg in state["context"])

@pytest.mark.asyncio
async def test_agent_persistence_restore(mock_llm):
    cp = MemoryCheckPointer()
    cp.save("restore_thread", {
        "context": [{"role": "user", "content": "Previous message"}],
        "checkPoint": {"key": "val"}
    })

    agent = Agent(tools=[], checkpointer=cp, thread_id="restore_thread")
    
    mock_llm.responses = [{"role": "assistant", "content": "Response after restore"}]
    
    await agent.invoke("New message")
    
    # Context should now have: system(default), user(Previous), user(New), assistant(Response)
    # Wait, in my implementation, if context is restored, it uses that.
    # Let's check agent.context
    assert agent.context[0]["content"] == "Previous message"
    assert agent.context[1]["content"] == "New message"
