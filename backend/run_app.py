###############################################################################
#  PyInstaller 入口
#
#  开发/CI 打包：
#    pyinstaller --noconfirm --clean backend/livestream.spec
#
#  与 `python app/main.py` 的区别：
#   - 打包后 sys.frozen=True，资源在 sys._MEIPASS（spec 把 frontend/dist 打进去）
#   - 工作目录切到可执行文件所在目录，data/、.env 都落在 exe 旁边
#   - 用 uvicorn.run(app 对象) 启动，避免冻结环境下 "app.main:app" 导入字符串失效
###############################################################################

import os
import sys


def _exe_dir() -> str:
    """可执行文件所在目录；开发模式为 backend/。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _prepare_paths() -> None:
    if getattr(sys, "frozen", False):
        # 数据目录、SQLite、.env 都放到 exe 旁边，避免写入临时解压目录
        os.chdir(_exe_dir())
        base = getattr(sys, "_MEIPASS", "")
        if base and base not in sys.path:
            sys.path.insert(0, base)
    else:
        backend_dir = _exe_dir()
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)


_prepare_paths()

import uvicorn  # noqa: E402

from app.main import (  # noqa: E402
    app,
    settings,
    _frontend_dist,
    _open_browser_when_ready,
)


def _browse_url() -> str:
    host = settings.app_host
    if host in ("", "0.0.0.0", "::"):
        host = "127.0.0.1"
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"  # IPv6 字面量
    return f"http://{host}:{settings.app_port}"


def main() -> None:
    url = _browse_url()
    print(f"LiveStream backend listening on {settings.app_host}:{settings.app_port}")
    print(f"Web UI: {url}/")
    print(f"API docs: {url}/docs")

    if settings.auto_open_browser:
        if os.path.isdir(_frontend_dist):
            _open_browser_when_ready(f"{url}/", f"{url}/api/health")
        else:
            print(f"Frontend build not found: {_frontend_dist}")

    uvicorn.run(app, host=settings.app_host, port=settings.app_port, reload=False)


if __name__ == "__main__":
    main()
