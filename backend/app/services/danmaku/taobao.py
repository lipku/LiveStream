###############################################################################
#  TaobaoCollector — 淘宝直播弹幕采集
#
#  淘宝直播无公开的弹幕 SDK，本采集器仿照 chrome-taobao-live-crx 项目的
#  tb_server.py，在本地启动一个 WebSocket 服务器，接收 Chrome 插件
#  （https://github.com/hotdogarea/chrome-taobao-live-crx）转发来的弹幕，
#  并转为统一的 DanmakuMessage 分发。
#
#  架构:
#    淘宝直播间 → Chrome 插件(捕获 JSONP 弹幕) → WS 客户端 → 本采集器(WS 服务器)
#
#  插件默认连接 ws://127.0.0.1:8765，请保持端口一致；若需改动，同步修改
#  插件 background.js 中的 new WebSocket(...) 地址。
###############################################################################

import json

import websockets

from app.services.danmaku.base import BaseDanmakuCollector, DanmakuMessage
from app.utils.logger import logger


class TaobaoCollector(BaseDanmakuCollector):
    """淘宝直播间弹幕采集器（本地 WebSocket 服务器，接收 Chrome 插件转发）"""

    def __init__(self, room_id: str = "",
                 listen_host: str = "127.0.0.1",
                 listen_port: int = 8765):
        super().__init__()
        self._room_id = room_id
        self._listen_host = listen_host
        self._listen_port = listen_port
        self._server: websockets.Server | None = None
        self._clients: set = set()  # 已连接的插件客户端，断开时统一关闭

    # ── 消息解析 ──────────────────────────────────────────────────

    def _parse_msg(self, raw: dict) -> DanmakuMessage | None:
        """将 Chrome 插件转发的 JSON 转为统一的 DanmakuMessage。

        插件消息格式（见 background.js 的 sendToServer）:
            {"type": "danmu", "data": {"content", "nickname", "time", "liveId", "userToken"}}
        """
        if not isinstance(raw, dict):
            return None

        # 插件目前仅发送 danmu 类型，兼容 danmaku 写法
        if raw.get("type") not in ("danmu", "danmaku"):
            return None

        data = raw.get("data") or {}
        content = (data.get("content") or "").strip()
        if not content:
            return None

        nickname = data.get("nickname") or "未知"
        return DanmakuMessage(
            platform="taobao",
            sender=nickname,
            content=content,
            msg_type="danmaku",
            raw_data=data,
        )

    # ── WebSocket 处理器 ───────────────────────────────────────────

    async def _handle(self, websocket):
        """处理来自 Chrome 插件的 WebSocket 连接"""
        self._clients.add(websocket)
        logger.info(f"Taobao WS client connected (total={len(self._clients)})")
        try:
            async for message in websocket:
                try:
                    raw = json.loads(message)
                    dm = self._parse_msg(raw)
                    if dm:
                        logger.info(f"[淘宝弹幕] {dm.sender}: {dm.content}")
                        await self._dispatch(dm)
                except json.JSONDecodeError:
                    logger.warning(f"Taobao WS invalid JSON: {message[:100]}")
                except Exception as e:
                    logger.warning(f"Taobao WS parse error: {e}")
        except websockets.exceptions.ConnectionClosed:
            logger.info("Taobao WS client disconnected")
        except Exception as e:
            logger.warning(f"Taobao WS handler error: {e}")
        finally:
            self._clients.discard(websocket)

    # ── 连接管理 ──────────────────────────────────────────────────

    async def connect(self, room_id: str):
        """启动本地 WebSocket 服务器接收插件消息"""
        self._room_id = room_id
        self._server = await websockets.serve(
            self._handle,
            self._listen_host,
            self._listen_port,
            ping_interval=None,  # 禁用 ping，避免插件侧连接问题
        )
        logger.info(
            f"Taobao collector listening on ws://{self._listen_host}:{self._listen_port}"
        )
        logger.info("请在 Chrome 插件 chrome-taobao-live-crx 中点击「开始捕获」")

    async def disconnect(self):
        """关闭 WebSocket 服务器"""
        # 先断开所有插件客户端，避免 wait_closed 阻塞在未断开的连接上
        for ws in list(self._clients):
            try:
                await ws.close()
            except Exception:
                pass
        self._clients.clear()

        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        logger.info("Taobao collector disconnected")
