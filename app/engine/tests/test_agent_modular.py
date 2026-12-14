import pytest
from typing import List, Dict, Any, Optional
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from agent.agent import Agent
from tools.wrapper import FunctionTool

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
    monkeypatch.setattr("agent.agent.call_model_async", mock_call)
    return mock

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

    cp = MemoryCheckPointer()
    agent = Agent(
        tools=[weather_tool],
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
