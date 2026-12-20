from pathlib import Path
from typing import Any, Dict, Optional

DATA_ROOT = Path.home() / ".test-agent"
MEMORY_DIR = DATA_ROOT / "memory"
USER_PROFILE_PATH = MEMORY_DIR / "user_profile.md"


class UserProfileStore:
    """用户画像存储：唯一落盘位置为 <DATA_ROOT>/memory/user_profile.md。"""

    def __init__(self, path: Optional[Path] = None) -> None:
        # 运行期解析默认路径，便于测试用 monkeypatch 替换模块常量
        self.path = path if path is not None else USER_PROFILE_PATH

    def read(self) -> Optional[str]:
        if not self.path.exists():
            return None
        return self.path.read_text(encoding="utf-8")

    def write(self, content: str) -> Dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(content, encoding="utf-8")
        return {"path": str(self.path), "bytes_written": len(content.encode("utf-8"))}


PROFILE_HEADER = "## 用户长期画像（来自 ~/.test-agent/memory/user_profile.md）"


def compose_system_prompt(base_prompt: str, profile: Optional[str]) -> str:
    """把用户画像拼接到 system prompt 之后；画像为空时原样返回。"""
    if not profile or not profile.strip():
        return base_prompt
    return f"{base_prompt}\n\n{PROFILE_HEADER}\n{profile.strip()}"
