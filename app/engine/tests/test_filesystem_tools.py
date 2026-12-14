from pathlib import Path

import pytest

import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from filesystem.local import LocalFileSystem
from tools.registry import TOOLS
from tools.wrapper import FunctionTool


def test_local_filesystem_reads_writes_edits_lists_globs_and_greps(tmp_path: Path):
    fs = LocalFileSystem()
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    file_path = project_dir / "hello.txt"

    write_result = fs.write_file(str(file_path), "hello agent\nsecond line\n")
    assert write_result["path"] == str(file_path)
    assert write_result["bytes_written"] > 0

    assert fs.read_file(str(file_path)) == "hello agent\nsecond line\n"

    edit_result = fs.edit_file(str(file_path), "hello agent", "hello filesystem")
    assert edit_result["replacements"] == 1
    assert fs.read_file(str(file_path)).startswith("hello filesystem")

    entries = fs.list_dir(str(project_dir))
    assert entries == [
        {
            "name": "hello.txt",
            "path": str(file_path),
            "type": "file",
        }
    ]

    assert fs.glob_files(str(project_dir / "*.txt")) == [str(file_path)]

    matches = fs.grep_text("filesystem", str(project_dir))
    assert matches == [
        {
            "path": str(file_path),
            "line_number": 1,
            "line": "hello filesystem",
        }
    ]


def test_local_filesystem_requires_absolute_paths(tmp_path: Path):
    fs = LocalFileSystem()

    with pytest.raises(ValueError, match="absolute path"):
        fs.read_file("relative.txt")

    with pytest.raises(ValueError, match="absolute path"):
        fs.glob_files("*.py")


@pytest.mark.asyncio
async def test_filesystem_tools_are_registered_and_callable(tmp_path: Path):
    file_path = tmp_path / "agent.txt"

    write_tool = FunctionTool(
        func=TOOLS["write_file"]["function"],
        name="write_file",
        description=TOOLS["write_file"]["description"],
        parameters=TOOLS["write_file"]["parameters"],
    )
    read_tool = FunctionTool(
        func=TOOLS["read_file"]["function"],
        name="read_file",
        description=TOOLS["read_file"]["description"],
        parameters=TOOLS["read_file"]["parameters"],
    )

    await write_tool(path=str(file_path), content="tool content")
    assert await read_tool(path=str(file_path)) == "tool content"

    for tool_name in [
        "list_dir",
        "glob_files",
        "grep_text",
        "read_file",
        "write_file",
        "edit_file",
    ]:
        assert tool_name in TOOLS
        assert "function" in TOOLS[tool_name]
        assert "parameters" in TOOLS[tool_name]
