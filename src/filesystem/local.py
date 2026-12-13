import glob
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List


class LocalFileSystem:
    """本地文件系统实现。

    当前版本不实现 workspace 沙箱，但所有入口都要求调用方传入绝对路径，
    这样交互式 Agent 可以先引导用户明确目标位置。
    """

    def list_dir(self, path: str) -> List[Dict[str, Any]]:
        directory = self._require_absolute_path(path)
        if not directory.is_dir():
            raise NotADirectoryError(f"Not a directory: {path}")

        entries = []
        for item in sorted(directory.iterdir(), key=lambda p: p.name):
            entries.append(
                {
                    "name": item.name,
                    "path": str(item),
                    "type": "directory" if item.is_dir() else "file",
                }
            )
        return entries

    def glob_files(self, pattern: str) -> List[str]:
        self._require_absolute_pattern(pattern)
        return sorted(
            path
            for path in glob.glob(pattern, recursive=True)
            if Path(path).is_file()
        )

    def grep_text(self, pattern: str, path: str) -> List[Dict[str, Any]]:
        target = self._require_absolute_path(path)
        regex = re.compile(pattern)
        matches: List[Dict[str, Any]] = []

        for file_path in self._iter_text_targets(target):
            try:
                with file_path.open("r", encoding="utf-8") as file:
                    for line_number, line in enumerate(file, start=1):
                        line_without_newline = line.rstrip("\n")
                        if regex.search(line_without_newline):
                            matches.append(
                                {
                                    "path": str(file_path),
                                    "line_number": line_number,
                                    "line": line_without_newline,
                                }
                            )
            except UnicodeDecodeError:
                continue

        return matches

    def read_file(self, path: str) -> str:
        file_path = self._require_absolute_path(path)
        return file_path.read_text(encoding="utf-8")

    def write_file(self, path: str, content: str) -> Dict[str, Any]:
        file_path = self._require_absolute_path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {
            "path": str(file_path),
            "bytes_written": len(content.encode("utf-8")),
        }

    def edit_file(
        self,
        path: str,
        old_text: str,
        new_text: str,
        replace_all: bool = False,
    ) -> Dict[str, Any]:
        if old_text == "":
            raise ValueError("old_text cannot be empty")

        file_path = self._require_absolute_path(path)
        content = file_path.read_text(encoding="utf-8")
        replace_count = content.count(old_text)
        if replace_count == 0:
            raise ValueError("old_text not found")

        max_replacements = -1 if replace_all else 1
        updated_content = content.replace(old_text, new_text, max_replacements)
        file_path.write_text(updated_content, encoding="utf-8")

        return {
            "path": str(file_path),
            "replacements": replace_count if replace_all else 1,
        }

    def _iter_text_targets(self, path: Path) -> Iterable[Path]:
        if path.is_file():
            yield path
            return

        if not path.is_dir():
            raise FileNotFoundError(f"Path not found: {path}")

        for item in path.rglob("*"):
            if item.is_file():
                yield item

    def _require_absolute_pattern(self, pattern: str) -> None:
        if not Path(pattern).is_absolute():
            raise ValueError("pattern must be an absolute path glob pattern")

    def _require_absolute_path(self, path: str) -> Path:
        file_path = Path(path)
        if not file_path.is_absolute():
            raise ValueError("path must be an absolute path")
        return file_path
