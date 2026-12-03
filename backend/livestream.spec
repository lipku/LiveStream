# -*- mode: python ; coding: utf-8 -*-
###############################################################################
#  PyInstaller 打包配置（LiveStream 后端，单文件）
#
#  在仓库根目录执行：
#    pyinstaller --noconfirm --clean backend/livestream.spec \
#        --distpath backend/dist --workpath backend/build
#
#  打包内容：
#    - backend/run_app.py（入口，启动 uvicorn 并托管前端）
#    - backend/app 及全部运行时依赖
#    - frontend/dist（编译后的 Web UI，挂载到 /）
#
#  说明：依赖里的 chromadb / onnxruntime / tokenizers / TikTokLive 等
#  含有动态导入或二进制资源，这里用 collect_all 做全量收集。
###############################################################################

import os

from PyInstaller.utils.hooks import (
    collect_all,
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
    copy_metadata,
)

SPEC_DIR = os.path.abspath(SPECPATH)  # backend/
PROJECT_ROOT = os.path.abspath(os.path.join(SPEC_DIR, '..'))
FRONTEND_DIST = os.path.join(PROJECT_ROOT, 'frontend', 'dist')

datas = []
binaries = []
hiddenimports = []


def add_all(package: str) -> None:
    """收集一个包的代码、数据与二进制；包不存在时跳过。"""
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
        datas.extend(pkg_datas)
        binaries.extend(pkg_binaries)
        hiddenimports.extend(pkg_hidden)
    except Exception as exc:  # noqa: BLE001
        print(f'[spec] skip collect_all({package}): {exc}')


def add_data(package: str) -> None:
    try:
        datas.extend(collect_data_files(package))
    except Exception as exc:  # noqa: BLE001
        print(f'[spec] skip collect_data_files({package}): {exc}')


def add_submodules(package: str) -> None:
    try:
        hiddenimports.extend(collect_submodules(package))
    except Exception as exc:  # noqa: BLE001
        print(f'[spec] skip collect_submodules({package}): {exc}')


# ── 前端静态资源 ───────────────────────────────────────────────
if not os.path.isdir(FRONTEND_DIST):
    raise SystemExit(
        f'frontend/dist 不存在：{FRONTEND_DIST}\n请先在 frontend/ 下执行 npm ci && npm run build'
    )
datas.append((FRONTEND_DIST, 'frontend/dist'))

# ── 运行时依赖里动态导入较多的包 ───────────────────────────────
for pkg in (
    'chromadb',
    'onnxruntime',
    'tokenizers',
    'tiktoken',
    'langchain_core',
    'langchain_openai',
    'langchain_chroma',
    'langchain_text_splitters',
    'openai',
    'bilibili_api',
    'TikTokLive',
    'tiktokliveproto',
    'kubernetes',
    'grpc',
    'posthog',
    'opentelemetry',
):
    add_all(pkg)

# chromadb 的 SQLite migrations 等数据文件
add_data('chromadb')

# ── uvicorn 的协议/生命周期实现是运行时按字符串动态导入的 ──────
hiddenimports += [
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.loops.asyncio',
    'uvicorn.loops.uvloop',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.http.h11_impl',
    'uvicorn.protocols.http.httptools_impl',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.protocols.websockets.websockets_impl',
    'uvicorn.protocols.websockets.wsproto_impl',
    'uvicorn.lifespan',
    'uvicorn.lifespan.on',
    'uvicorn.lifespan.off',
    'uvicorn.config',
    'uvicorn.server',
]

# ── SQLAlchemy 异步 SQLite 方言 ────────────────────────────────
hiddenimports += [
    'sqlalchemy.dialects.sqlite',
    'sqlalchemy.dialects.sqlite.aiosqlite',
    'sqlalchemy.ext.asyncio',
    'aiosqlite',
]

# ── 弹幕采集器在 manager.py 里按平台延迟导入 ───────────────────
hiddenimports += [
    'app.services.danmaku.bilibili',
    'app.services.danmaku.douyin',
    'app.services.danmaku.wxlive',
    'app.services.danmaku.tiktok',
    'app.services.danmaku.taobao',
]

# 本项目的 app 包显式列出，避免函数内延迟导入被漏掉
hiddenimports += [
    'app',
    'app.main',
    'app.api',
    'app.config',
    'app.database',
    'app.models',
    'app.schemas',
    'app.utils.logger',
    'app.services.llm_service',
    'app.services.knowledge_base',
    'app.services.livetalking_client',
    'app.services.play_queue',
    'app.services.script_manager',
    'app.services.tts_service',
    'app.services.danmaku.base',
    'app.services.danmaku.manager',
]

# multipart：不同版本导入名不同
hiddenimports += ['multipart', 'python_multipart']

# ── 需要 importlib.metadata 读取版本号的包 ─────────────────────
for dist in (
    'fastapi',
    'uvicorn',
    'pydantic',
    'sqlalchemy',
    'openai',
    'chromadb',
    'langchain-core',
    'langchain-openai',
    'langchain-chroma',
    'tiktoken',
    'tokenizers',
    'onnxruntime',
    'bilibili-api-python',
    'tiktoklive',
):
    try:
        datas.extend(copy_metadata(dist))
    except Exception as exc:  # noqa: BLE001
        print(f'[spec] skip copy_metadata({dist}): {exc}')

# ── 二进制依赖兜底 ─────────────────────────────────────────────
for pkg in ('onnxruntime', 'tokenizers', 'grpc'):
    try:
        binaries.extend(collect_dynamic_libs(pkg))
    except Exception as exc:  # noqa: BLE001
        print(f'[spec] skip collect_dynamic_libs({pkg}): {exc}')

a = Analysis(
    [os.path.join(SPEC_DIR, 'run_app.py')],
    pathex=[SPEC_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'pandas',
        'IPython',
        'jupyter',
        'notebook',
        'pytest',
        'torch',
        'torchvision',
        'tensorflow',
        'playwright',
        'selenium',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='LiveStream',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
