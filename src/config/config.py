import os
from pathlib import Path
from dotenv import load_dotenv

# 获取项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# 加载 .env 文件
env_path = BASE_DIR / ".env"
load_dotenv(dotenv_path=env_path)

class Config:
    """配置类，从环境变量中读取配置"""
    API_KEY = os.getenv("DEEPSEEK_API_KEY")
    API_BASE = os.getenv("DEEPSEEK_API_BASE", "https://api.deepseek.com")

    @classmethod
    def validate(cls):
        """校验必要配置是否存在"""
        if not cls.API_KEY:
            raise ValueError("未在环境变量中找到 DEEPSEEK_API_KEY")

config = Config()
