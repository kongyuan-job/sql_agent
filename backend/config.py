"""
DataAgent 配置管理模块
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """应用配置"""
    
    # DeepSeek API 配置
    deepseek_api_key: str = Field(default="", description="DeepSeek API Key")
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com",
        description="DeepSeek API Base URL"
    )
    deepseek_model: str = Field(
        default="deepseek-chat",
        description="DeepSeek 模型名称"
    )
    
    # 数据库配置
    database_path: str = Field(
        default="data/business.db",
        description="SQLite 数据库路径"
    )
    
    # API 配置
    api_host: str = Field(default="127.0.0.1", description="API 服务地址")
    api_port: int = Field(default=8000, description="API 服务端口")
    
    # 前端配置
    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"],
        description="允许的跨域来源"
    )
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


# 获取项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# 确保数据目录存在
DATA_DIR.mkdir(parents=True, exist_ok=True)

# 全局配置实例
settings = Settings()
