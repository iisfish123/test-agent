from typing import Any, Dict, List, Protocol


class FileSystem(Protocol):
    """文件系统能力协议，要求调用方显式传入绝对路径。"""

    def list_dir(self, path: str) -> List[Dict[str, Any]]:
        """列出指定目录下的直接子项。"""
        ...

    def glob_files(self, pattern: str) -> List[str]:
        """根据绝对路径 glob 模式查找文件。"""
        ...

    def grep_text(self, pattern: str, path: str) -> List[Dict[str, Any]]:
        """在文件或目录中按正则表达式搜索文本。"""
        ...

    def read_file(self, path: str) -> str:
        """读取文本文件内容。"""
        ...

    def write_file(self, path: str, content: str) -> Dict[str, Any]:
        """写入文本文件内容，必要时创建父目录。"""
        ...

    def edit_file(
        self,
        path: str,
        old_text: str,
        new_text: str,
        replace_all: bool = False,
    ) -> Dict[str, Any]:
        """将文件中的旧文本替换为新文本。"""
        ...
