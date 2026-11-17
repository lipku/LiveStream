###############################################################################
#  应用配置 — 非业务参数（数据库、路径、队列等基础设施）
#
#  LLM / Embedding / LiveTalking 等业务参数请在前端「系统配置」页面修改，
#  存储在 DB 的 app_settings 表中，重启后生效。
###############################################################################

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """基础设施配置（.env 或环境变量）"""

    # ── Database ──
    database_url: str = "sqlite+aiosqlite:///data/livestream.db"

    # ── Queue ──
    queue_min_size: int = 2
    queue_auto_fill_interval: float = 3.0

    # ── Memory ──
    memory_window_size: int = 10

    # ── Knowledge Base ──
    knowledge_docs_path: str = "data/knowledge"
    chroma_persist_path: str = "data/chroma_db"

    # ── App ──
    app_host: str = "0.0.0.0"
    app_port: int = 8020
    cors_origins: str = "*"
    # 直接运行 `python app/main.py` 时，服务就绪后自动用默认浏览器打开控制台
    auto_open_browser: bool = True

    # ── Multi-avatar ──
    # 开启后，send_text/send_audio 在存在多个角色时随机选择一个 avatar 发送
    multiavatar_random: bool = True

    # ── TTS 本地服务 ──
    # 合成音频的临时目录（每天一个子文件夹，自动清理 retention_days 天前的）
    tts_temp_dir: str = "data/tts_cache"
    tts_retention_days: int = 5

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # 忽略 .env 中的旧字段（已迁移到 DB）


def load_settings() -> Settings:
    return Settings()
