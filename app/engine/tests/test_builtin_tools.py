import os
import sys

sys.path.append(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from tools.registry import get_tools

EXPECTED = {
    "list_dir",
    "glob_files",
    "grep_text",
    "read_file",
    "write_file",
    "edit_file",
    "read_user_profile",
    "update_user_profile",
    "web_search",
}


def test_builtin_tools_registered():
    names = {t.name for t in get_tools()}
    assert EXPECTED <= names


def test_each_builtin_has_schema():
    for tool_obj in get_tools():
        schema = tool_obj.to_openai_schema()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == tool_obj.name
        assert "parameters" in schema["function"]


def test_get_user_removed():
    names = {t.name for t in get_tools()}
    assert "get_user" not in names
