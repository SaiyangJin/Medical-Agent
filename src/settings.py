"""集中配置：从环境变量或项目根目录的 .env 读取，全局只解析一次。"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# src/settings.py -> parents[0] 是 src，parents[1] 是项目根目录
ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env 里有暂时用不到的变量也不报错
    )

    # 全部必填：值只能来自环境变量或 .env，代码里不写任何默认值。
    # 环境变量名 DASHSCOPE_API_KEY 会自动映射到 dashscope_api_key（大小写不敏感）。

    # ---------- 大模型 ----------
    dashscope_api_key: str = Field(..., description="阿里云百炼 API Key")
    byte_dance_api_key: str = Field(..., description="字节跳动方舟 API Key，可留空字符串")

    llm_base_url: str = Field(..., description="OpenAI 兼容接口地址")
    llm_model: str = Field(..., description="对话模型名")
    embedding_model: str = Field(..., description="向量模型名")
    llm_timeout: int = Field(..., description="大模型超时时间（毫秒）")

    # ---------- PostgreSQL ----------
    database_url: str = Field(..., description="SQLAlchemy 连接串（带 +psycopg）")

    # ---------- Redis ----------
    redis_host: str = Field(..., description="Redis 地址")
    redis_port: int = Field(..., description="Redis 端口")
    redis_db: int = Field(..., description="Redis 库编号")
    redis_password: str = Field(..., description="Redis 密码")

    # ---------- Neo4j ----------
    neo4j_uri: str = Field(..., description="Neo4j bolt 地址")
    neo4j_user: str = Field(..., description="Neo4j 用户名")
    neo4j_password: str = Field(..., description="Neo4j 密码")

    # ---------- 应用 ----------
    app_host: str = Field(..., description="FastAPI 监听地址")
    app_port: int = Field(..., description="FastAPI 监听端口")
    user_id: str = Field(..., description="未接入登录前的固定用户 ID")
    app_name: str = Field(..., description="应用名称，用于 FastAPI/OpenAPI 标题")
    app_debug: bool = Field(..., description="是否开启调试模式")

    # ---------- 日志 ----------
    log_level: str = Field(..., description="日志级别")
    log_dir: str = Field(..., description="日志目录")

    # ---------- MCP ----------
    mcp_calculator_url: str = Field(..., description="医学计算器 MCP 服务地址")

    # ---------- 派生配置 ----------
    @property
    def postgres_dsn(self) -> str:
        """psycopg 连接池用的 DSN，去掉 SQLAlchemy 的驱动前缀。"""
        return self.database_url.replace("postgresql+psycopg://", "postgresql://")


@lru_cache
def get_settings() -> Settings:
    """带缓存，多次调用也只解析一次 .env。"""
    return Settings()


settings = get_settings()
