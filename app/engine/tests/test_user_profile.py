import os
import sys
from pathlib import Path

import pytest

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from memory.user_profile import UserProfileStore, compose_system_prompt


def test_read_returns_none_when_file_missing(tmp_path: Path):
    store = UserProfileStore(path=tmp_path / "user_profile.md")
    assert store.read() is None


def test_write_then_read_roundtrip(tmp_path: Path):
    store = UserProfileStore(path=tmp_path / "memory" / "user_profile.md")
    result = store.write("# 用户画像\n- 偏好深色主题\n")

    assert result["path"] == str(tmp_path / "memory" / "user_profile.md")
    assert result["bytes_written"] > 0
    assert store.read() == "# 用户画像\n- 偏好深色主题\n"


def test_compose_prompt_without_profile_returns_base():
    assert compose_system_prompt("BASE", None) == "BASE"
    assert compose_system_prompt("BASE", "   ") == "BASE"


def test_compose_prompt_with_profile_appends_section():
    result = compose_system_prompt("BASE", "  偏好简洁  ")
    assert result.startswith("BASE")
    assert "偏好简洁" in result


from executor.tool_executor import ToolExecutor
from filesystem.local import LocalFileSystem
from tools.context import ToolContext
from tools.registry import get_tools


@pytest.mark.asyncio
async def test_user_profile_tools_are_registered_and_callable(tmp_path: Path):
    store = UserProfileStore(path=tmp_path / "user_profile.md")
    executor = ToolExecutor(
        ctx=ToolContext(filesystem=LocalFileSystem(), user_profile=store)
    )

    names = {t.name for t in get_tools()}
    assert {"read_user_profile", "update_user_profile"} <= names

    write_result = await executor.execute("update_user_profile", {"content": "画像A"})
    assert write_result.ok is True

    read_result = await executor.execute("read_user_profile", {})
    assert read_result.ok is True
    assert read_result.output == "画像A"


from agent.agent import Agent


def test_effective_system_prompt_without_profile(monkeypatch, tmp_path: Path):
    import memory.user_profile as up

    monkeypatch.setattr(up, "USER_PROFILE_PATH", tmp_path / "missing.md")
    agent = Agent()
    assert agent.effective_system_prompt() == agent.system_prompt


def test_effective_system_prompt_includes_profile(monkeypatch, tmp_path: Path):
    import memory.user_profile as up

    profile_file = tmp_path / "user_profile.md"
    profile_file.write_text("偏好：深色主题", encoding="utf-8")
    monkeypatch.setattr(up, "USER_PROFILE_PATH", profile_file)

    agent = Agent()
    prompt = agent.effective_system_prompt()
    assert agent.system_prompt in prompt
    assert "偏好：深色主题" in prompt


@pytest.mark.asyncio
async def test_invoke_injects_profile_into_system_message(monkeypatch, tmp_path: Path):
    import memory.user_profile as up
    import agent.agent as agent_mod

    profile_file = tmp_path / "user_profile.md"
    profile_file.write_text("画像X", encoding="utf-8")
    monkeypatch.setattr(up, "USER_PROFILE_PATH", profile_file)

    async def fake_call_model(context, schemas):
        return {"role": "assistant", "content": "done"}

    monkeypatch.setattr(agent_mod, "call_model_async", fake_call_model)

    agent = agent_mod.Agent()
    await agent.invoke("hi")
    assert "画像X" in agent.context[0]["content"]
