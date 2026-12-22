import os
import sys
from typing import Any, Dict, List, Optional

import pytest
from pydantic import BaseModel

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from agent.agent import Agent
from tools.decorator import tool
from tools.registry import get


class WeatherParams(BaseModel):
    city: str


@tool
def get_weather(params: WeatherParams) -> dict:
    """Get weather"""
    return {"city": params.city, "weather": "sunny"}


class MockLLM:
    def __init__(self):
        self.call_count = 0
        self.responses: List[Dict[str, Any]] = []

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


class MemoryCheckPointer:
    def __init__(self):
        self.storage: Dict[str, Any] = {}

    def save(self, thread_id: str, state: Dict[str, Any]) -> None:
        self.storage[thread_id] = state

    def load(self, thread_id: str) -> Optional[Dict[str, Any]]:
        return self.storage.get(thread_id)


@pytest.mark.asyncio
async def test_agent_full_flow(mock_llm):
    weather_tool = get("get_weather")
    cp = MemoryCheckPointer()
    agent = Agent(tools=[weather_tool], checkpointer=cp, thread_id="test_thread")

    mock_llm.responses = [
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "get_weather",
                        "arguments": '{"city": "Beijing"}',
                    },
                }
            ],
        },
        {"role": "assistant", "content": "The weather in Beijing is sunny."},
    ]

    result = await agent.invoke("What is the weather in Beijing?")

    assert result == "The weather in Beijing is sunny."
    assert mock_llm.call_count == 2

    state = cp.load("test_thread")
    assert state is not None
    assert any(msg["role"] == "tool" for msg in state["context"])


@pytest.mark.asyncio
async def test_agent_persistence_restore(mock_llm):
    cp = MemoryCheckPointer()
    cp.save(
        "restore_thread",
        {
            "context": [{"role": "user", "content": "Previous message"}],
            "checkPoint": {"key": "val"},
        },
    )

    agent = Agent(tools=[], checkpointer=cp, thread_id="restore_thread")
    mock_llm.responses = [{"role": "assistant", "content": "Response after restore"}]

    await agent.invoke("New message")

    assert agent.context[0]["content"] == "Previous message"
    assert agent.context[1]["content"] == "New message"


def test_build_schemas_uses_pydantic():
    agent = Agent(tools=[get("get_weather")])
    schema = agent.build_schemas()[0]
    assert schema["function"]["name"] == "get_weather"
    assert schema["function"]["parameters"]["properties"]["city"]["type"] == "string"
