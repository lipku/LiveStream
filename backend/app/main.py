###############################################################################
#  FastAPI 主入口
#
#  启动方式：
#    cd backend && python -m app.main
#    uvicorn app.main:app --port 8020
#    python backend/app/main.py  （项目根目录也支持）
###############################################################################

import sys, os

# ── PyInstaller 兼容：资源路径解析 ──────────────────────────────────────────
#  开发模式：基于 __file__ 向上找到 backend/ 目录
#  打包模式：sys._MEIPASS 是 PyInstaller 的临时解压目录，资源都放在其根下
def _get_backend_dir() -> str:
    """返回 backend/ 目录的绝对路径，兼容开发与 PyInstaller 打包"""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _resolve_resource(*segments: str) -> str:
    """拼接资源路径。打包后相对 sys._MEIPASS，开发模式相对 backend/。"""
    return os.path.join(_get_backend_dir(), *segments)


# 确保 backend/ 在 sys.path 中（支持从任意目录启动）
_backend_dir = _get_backend_dir()
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import load_settings
from app.database import init_db, async_session
from app.utils.logger import logger

settings = load_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化所有服务，关闭时清理资源"""
    logger.info("Starting LiveStream backend...")
    await init_db()
    logger.info("Database initialized")

    # 1. 加载 DB Settings（优先于 .env / 默认值）
    from app.models import Persona, AppSettings
    from sqlalchemy import select

    async with async_session() as db:
        # Persona
        result = await db.execute(select(Persona).limit(1))
        persona = result.scalar_one_or_none()
        if persona is None:
            persona = Persona(**Persona.default_dict())
            db.add(persona)
            await db.commit()
            await db.refresh(persona)
            logger.info("Created default persona")
        persona_dict = persona.to_dict()

        # AppSettings（DB 存储的配置，首次自动创建）
        result = await db.execute(select(AppSettings).limit(1))
        db_settings = result.scalar_one_or_none()
        if db_settings is None:
            db_settings = AppSettings(**AppSettings.defaults())
            db.add(db_settings)
            await db.commit()
            await db.refresh(db_settings)
            logger.info("Created default app settings")
        s = db_settings  # shorthand

    # 同步 key 到环境变量（LangChain / OpenAI SDK 从环境变量读取）
    import os
    if s.llm_api_key:
        os.environ["OPENAI_API_KEY"] = s.llm_api_key
    if s.embedding_api_key:
        os.environ["EMBEDDING_API_KEY"] = s.embedding_api_key

    # 2. 初始化 LLMService（使用 DB 中的配置）
    from app.services.llm_service import LLMService

    app.state.llm_service = LLMService(
        persona_dict,
        llm_api_key=s.llm_api_key,
        llm_base_url=s.llm_base_url,
        llm_model=s.llm_model,
        embedding_api_key=s.embedding_api_key,
        embedding_base_url=s.embedding_base_url,
        embedding_model=s.embedding_model,
    )
    try:
        await app.state.llm_service.init_knowledge_base()
    except Exception as e:
        logger.warning(f"Knowledge base init skipped: {e}")
    logger.info(f"LLM service initialized: model={s.llm_model}")

    # 3. 初始化数字人客户端（本地引擎 / 云服务，由 livetalking_mode 决定）
    from app.services.livetalking_client import create_lt_client

    app.state.lt_client = create_lt_client(
        base_url=s.livetalking_base_url,
        transport=s.livetalking_transport,
        mode=s.livetalking_mode,
        cloud_base_url=s.cloud_base_url,
        cloud_token=s.cloud_token,
        multiavatar_random=settings.multiavatar_random,
    )
    if s.livetalking_mode == "cloud":
        logger.info(f"LiveTalking client initialized: cloud {s.cloud_base_url or '(未配置)'} (transport=webrtc)")
    else:
        logger.info(f"LiveTalking client initialized: {s.livetalking_base_url} (transport={s.livetalking_transport})")

    # 3.5 初始化 TTS 本地服务（OpenAI 兼容 /v1/audio/speech）
    from app.services.tts_service import TTSService

    app.state.tts_service = TTSService(
        enabled=s.tts_enabled,
        base_url=s.tts_base_url,
        model=s.tts_model,
        voice_id=s.tts_voice_id,
        temp_dir=settings.tts_temp_dir,
        retention_days=settings.tts_retention_days,
    )
    logger.info(f"TTS service initialized: enabled={s.tts_enabled}, model={s.tts_model}")

    # 4. 播放队列和弹幕采集器在直播启动时懒初始化
    app.state.play_queue = None
    app.state.collector = None

    yield

    logger.info("Shutting down LiveStream backend...")
    if app.state.collector:
        try:
            await app.state.collector.disconnect()
        except Exception:
            pass
    if app.state.tts_service:
        try:
            await app.state.tts_service.close()
        except Exception:
            pass


app = FastAPI(
    title="LiveStream",
    description="数字人直播控制系统",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 设置默认 state（lifespan 启动后会被覆盖）
app.state.llm_service = None
app.state.lt_client = None
app.state.tts_service = None
app.state.play_queue = None
app.state.collector = None


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": "0.1.0"}


# 注册所有路由
from app.api import router
app.include_router(router)

# 生产模式：托管前端编译产物
# 开发模式：frontend/dist 在 backend/ 的父目录下
# PyInstaller 打包：frontend/dist 通过 --add-data 打入 sys._MEIPASS/frontend/dist
if getattr(sys, "frozen", False):
    _frontend_dist = os.path.join(sys._MEIPASS, "frontend", "dist")
else:
    _frontend_dist = os.path.join(_backend_dir, "..", "frontend", "dist")
if os.path.isdir(_frontend_dist):
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")
    logger.info(f"Serving frontend from: {_frontend_dist}")


def _open_browser_when_ready(url: str, health_url: str, timeout: float = 30.0):
    """后台等待服务可访问后用默认浏览器打开页面。

    uvicorn 是阻塞运行，直接在主线程里打开会因为端口还没监听而白屏，
    所以用守护线程轮询 /api/health，就绪后再打开；超时也照样打开，
    至少能让用户看到连接错误而不是毫无反应。
    """
    import threading
    import time
    import urllib.request
    import webbrowser

    # 回环地址不应走系统代理，否则探测会被 http_proxy 劫持
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _worker():
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with opener.open(health_url, timeout=1) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.3)
        else:
            logger.warning(f"Backend not ready in {timeout:g}s, opening {url} anyway")

        try:
            if webbrowser.open(url):
                logger.info(f"Opened browser: {url}")
            else:
                logger.warning(f"No browser available; open manually: {url}")
        except Exception as e:
            logger.warning(f"Failed to open browser ({e}); open manually: {url}")

    threading.Thread(target=_worker, name="open-browser", daemon=True).start()


if __name__ == "__main__":
    import uvicorn

    # 0.0.0.0 / :: 是监听地址，浏览器要访问回环地址
    browse_host = "127.0.0.1" if settings.app_host in ("", "0.0.0.0", "::") else settings.app_host
    if ":" in browse_host and not browse_host.startswith("["):
        browse_host = f"[{browse_host}]"  # IPv6 字面量
    base_url = f"http://{browse_host}:{settings.app_port}"

    logger.info(f"Starting backend on {settings.app_host}:{settings.app_port}")
    logger.info(f"Web UI: {base_url}/")
    logger.info(f"API docs: {base_url}/docs")

    if settings.auto_open_browser:
        if os.path.isdir(_frontend_dist):
            _open_browser_when_ready(f"{base_url}/", f"{base_url}/api/health")
        else:
            logger.warning(
                f"Frontend build not found ({_frontend_dist}); skip auto-open. "
                "Run `cd frontend && npm run build`, or use `npm run dev`."
            )

    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
    )
