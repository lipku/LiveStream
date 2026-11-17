###############################################################################
#  LiveTalkingClient — LiveTalking HTTP + SSE 客户端
#
#  播放结束事件有两种来源，由 transport 决定：
#    webrtc           — 前端直连 POST /offer 建 PeerConnection，
#                       session 由 offer 创建，事件走 datachannel（本类不开 SSE）
#    其他(virtualcam/rtmp/rtcpush/livekit) — 前端不连视频，
#                       LiveTalking 启动时已建好 session，本类通过 SSE 收事件
#
#  LiveTalking API（参考 docs/api.md）:
#    POST /human        — 发送文字（type: "echo" 直接 TTS）
#    POST /humanaudio   — 上传音频文件
#    POST /is_speaking  — 查询是否正在说话
#    POST /interrupt_talk — 打断
#    GET  /sse?sessionid=... — SSE 事件流（接收 status: start/end）
###############################################################################

import asyncio
import inspect
import json
import os
import random
from typing import Callable, Optional

import aiohttp
import httpx
from app.utils.logger import logger

# 非 webrtc 模式下 LiveTalking 启动时预建的 session id
DEFAULT_SESSION_ID = "0"


class LiveTalkingError(RuntimeError):
    """调用 LiveTalking 接口失败：HTTP 非 2xx / 响应不是 JSON / 业务 code != 0"""


def use_sse_for(transport: str) -> bool:
    """webrtc 走 datachannel，其余 transport 走 SSE"""
    return (transport or "webrtc") != "webrtc"


class LiveTalkingClient:
    """管理与 LiveTalking 服务器的连接（HTTP，非 webrtc 模式额外开 SSE）"""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8010",
        multiavatar_random: bool = False,
        transport: str = "webrtc",
    ):
        self.base_url = base_url.rstrip("/")
        self.transport = transport or "webrtc"
        self.session_id: Optional[str] = None
        # 多角色：multiavatar 来自 LiveTalking admin sessions API，random 开关来自 env
        self.multiavatar: list[dict] = []
        self.multiavatar_random = multiavatar_random
        self._http: Optional[httpx.AsyncClient] = None
        self._sse_task: Optional[asyncio.Task] = None
        self._playback_callbacks: list[Callable] = []
        self._running = False
        self._http = httpx.AsyncClient(timeout=30.0)

    # ── Session 管理 ──────────────────────────────────────────────

    async def fetch_sessions(self) -> list[dict]:
        """获取 LiveTalking 活跃 session 列表"""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(f"{self.base_url}/api/admin/sessions")
                data = resp.json()
                if data.get("code") == 0:
                    sessions = data.get("data", {}).get("sessions", [])
                    logger.info(f"Fetched {len(sessions)} LiveTalking sessions")
                    return sessions
                else:
                    logger.warning(f"LiveTalking sessions API error: {data}")
                    return []
        except Exception as e:
            logger.error(f"Failed to fetch LiveTalking sessions: {e}")
            return []

    def set_session(self, session_id: str):
        """设置要使用的 session"""
        self.session_id = session_id
        logger.info(f"LiveTalking session set: {session_id}")

    async def fetch_multiavatar(self) -> list[dict]:
        """获取当前 session 的 multiavatar 配置（来自 admin sessions API）"""
        if not self.session_id:
            self.multiavatar = []
            return []
        sessions = await self.fetch_sessions()
        for s in sessions:
            if s.get("sessionid") == self.session_id:
                raw = s.get("multiavatar") or []
                self.multiavatar = [
                    a for a in raw
                    if isinstance(a, dict) and (a.get("avatarid") or a.get("avatar_id"))
                ]
                logger.info(f"Fetched {len(self.multiavatar)} avatars for session {self.session_id}")
                return self.multiavatar
        self.multiavatar = []
        return []

    def _pick_random_avatar(self) -> Optional[str]:
        """如开启随机形象且存在多个 avatar，随机返回一个 avatarid"""
        if not self.multiavatar_random or len(self.multiavatar) < 2:
            return None
        avatar = random.choice(self.multiavatar)
        return avatar.get("avatarid") or avatar.get("avatar_id")

    # ── 响应解析 ──────────────────────────────────────────────────

    @staticmethod
    def _parse(resp: httpx.Response, api: str) -> dict:
        """解析 LiveTalking 的 JSON 响应。

        服务端出错时返回的可能既不是预期的 JSON 也不是 200：空 body、aiohttp 的
        错误页、静态目录兜底的 HTML 都有可能。直接 resp.json() 只会抛
        JSONDecodeError，把真正的状态码和 body 一起吞掉，所以这里统一兜底，
        把这两样带进异常里。
        """
        body = resp.text
        try:
            data = resp.json()
        except ValueError:
            logger.error(f"LiveTalking {api} 返回非 JSON（HTTP {resp.status_code}）: {body[:200]!r}")
            raise LiveTalkingError(f"{api} HTTP {resp.status_code}: {body[:200] or '(空响应)'}")

        if resp.status_code >= 400:
            logger.error(f"LiveTalking {api} HTTP {resp.status_code}: {str(data)[:200]}")
            raise LiveTalkingError(f"{api} HTTP {resp.status_code}: {str(data)[:200]}")

        return data

    # ── 连接 ──────────────────────────────────────────────────────

    async def connect(self):
        """绑定 session；非 webrtc 模式额外启动 SSE 监听"""
        if not self.session_id:
            raise ValueError("session_id not set, call set_session() first")

        # 重复 connect 时先清掉上一次的监听与回调，避免任务泄漏 / 重复触发
        if self._sse_task or self._playback_callbacks:
            await self.disconnect()

        self._running = True

        # 获取多角色配置（供随机形象 / LLM 自动选择角色使用）
        await self.fetch_multiavatar()

        if use_sse_for(self.transport):
            self._sse_task = asyncio.create_task(self._sse_connect())
            logger.info(f"LiveTalkingClient connected via SSE (transport={self.transport}, session={self.session_id})")
        else:
            logger.info(f"LiveTalkingClient connected (transport=webrtc, session={self.session_id})")

    async def disconnect(self):
        """断开连接，停止 SSE 监听"""
        self._running = False

        if self._sse_task:
            self._sse_task.cancel()
            try:
                await self._sse_task
            except asyncio.CancelledError:
                pass
            self._sse_task = None

        self._playback_callbacks.clear()
        logger.info("LiveTalkingClient disconnected")

    # ── SSE 监听（非 webrtc 模式的播放状态）─────────────────────────

    async def _sse_connect(self):
        """SSE 客户端：GET /sse?sessionid=... → 监听播放 start/end 事件"""
        sse_url = f"{self.base_url}/sse?sessionid={self.session_id}"

        retry_delay = 1
        max_retry_delay = 30

        # SSE 是长连接，必须禁用 aiohttp 默认的 5 分钟 total 超时。
        # ClientSession() 默认 ClientTimeout(total=300)：5 分钟一到就中断流并抛
        # 内置 TimeoutError（不是 ClientError，且 message 为空），日志表现为
        # "SSE unexpected error:"。更糟的是重连窗口里 LiveTalking 推送的
        # status:end 会丢（服务端每条 SSE 连接一个独立队列），话术循环随之卡住。
        # 总超时与读超时都设为 None；仅保留连接建立的超时，防止卡在握手阶段。
        timeout = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=None)

        while self._running:
            session = None
            try:
                session = aiohttp.ClientSession(timeout=timeout)
                async with session.get(sse_url) as resp:
                    if resp.status != 200:
                        # session 可能还没建好（LiveTalking 未启动/未就绪），退避后重试
                        logger.warning(f"SSE connection failed: HTTP {resp.status} (session={self.session_id})")
                        raise aiohttp.ClientError(f"HTTP {resp.status}")

                    logger.info(f"SSE connected: {sse_url}")
                    retry_delay = 1

                    async for line in resp.content:
                        if not self._running:
                            break
                        try:
                            text = line.decode("utf-8").strip()
                            if not text or text.startswith(":"):
                                continue  # SSE 注释行或空行
                            if text.startswith("data: "):
                                data = json.loads(text[6:])  # 去掉 "data: " 前缀
                                status = data.get("status")
                                if status == "end":
                                    logger.info("LiveTalking playback ended (SSE)")
                                    await self._fire_playback_ended()
                                elif status == "start":
                                    logger.info(f"LiveTalking playback started (SSE): {data.get('text', '')[:50]}")
                        except json.JSONDecodeError:
                            pass
                        except Exception as e:
                            logger.warning(f"SSE line parse error: {e}")

            except asyncio.CancelledError:
                break
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as e:
                # 断流/超时属于可恢复错误，按警告处理并退避重连。
                # 注意 asyncio.TimeoutError 在 3.11+ 是 OSError 子类但不是
                # aiohttp.ClientError，必须单独列出，否则会被下面的兜底
                # 当成 "unexpected" 刷 error 日志。
                logger.warning(f"SSE connection error: {type(e).__name__}: {e}")
            except Exception as e:
                logger.error(f"SSE unexpected error: {type(e).__name__}: {e}")
            finally:
                if session and not session.closed:
                    await session.close()

            if self._running:
                logger.info(f"SSE reconnecting in {retry_delay}s...")
                await asyncio.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, max_retry_delay)

        logger.info("SSE listener stopped")

    def on_playback_ended(self, callback: Callable):
        """注册播放结束回调（一段话说完时触发，用于播放队列下一条）"""
        self._playback_callbacks.append(callback)
        logger.info(f"Playback-ended callback registered (total={len(self._playback_callbacks)})")

    async def _fire_playback_ended(self):
        """通知所有播放结束回调"""
        for cb in self._playback_callbacks:
            try:
                if inspect.iscoroutinefunction(cb):
                    await cb()
                else:
                    cb()
            except Exception as exc:
                logger.warning(f"Playback callback error: {exc}")

    # ── 发送 ──────────────────────────────────────────────────────

    async def send_text(self, text: str, avatarid: Optional[str] = None):
        """通过 /human 接口发送文字（echo 模式直接 TTS）。

        avatarid 显式传入时优先使用（如 LLM 自动选择的角色）；
        否则在开启随机形象且存在多个角色时随机选择。
        """
        if not self._http:
            raise RuntimeError("Not connected")

        avatarid = avatarid or self._pick_random_avatar()
        payload = {
            "sessionid": self.session_id,
            "text": text,
            "type": "echo",
        }
        if avatarid:
            payload["avatarid"] = avatarid

        resp = await self._http.post(f"{self.base_url}/human", json=payload)
        data = self._parse(resp, "/human")
        if data.get("code") != 0:
            logger.warning(f"LiveTalking /human returned error: {data}")
            raise LiveTalkingError(f"/human: {data.get('msg') or data}")
        return data

    async def send_audio(self, audio_path: str, avatarid: Optional[str] = None):
        """通过 /humanaudio 接口上传音频文件。

        avatarid 语义同 send_text。
        """
        if not self._http:
            raise RuntimeError("Not connected")

        if not os.path.exists(audio_path):
            logger.error(f"Audio file not found: {audio_path}")
            raise LiveTalkingError(f"音频文件不存在: {audio_path}")

        avatarid = avatarid or self._pick_random_avatar()
        data = {"sessionid": self.session_id}
        if avatarid:
            data["avatarid"] = avatarid

        with open(audio_path, "rb") as f:
            resp = await self._http.post(
                f"{self.base_url}/humanaudio",
                data=data,
                files={"file": (os.path.basename(audio_path), f)},
            )
        result = self._parse(resp, "/humanaudio")
        if result.get("code") != 0:
            logger.warning(f"LiveTalking /humanaudio returned error: {result}")
            raise LiveTalkingError(f"/humanaudio: {result.get('msg') or result}")
        return result

    async def convert_media(self, video_path: str) -> dict:
        """上传视频到 LiveTalking 转换（解压为帧序列+音频），返回 {media_path, ...}"""
        if not self._http:
            raise RuntimeError("Not connected")

        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        with open(video_path, "rb") as f:
            resp = await self._http.post(
                f"{self.base_url}/convert_custom_media",
                files={"file": (os.path.basename(video_path), f)},
            )
        data = self._parse(resp, "/convert_custom_media")
        if data.get("code") != 0:
            logger.error(f"convert_custom_media failed: {data}")
            raise LiveTalkingError(f"Convert media failed: {data.get('msg', 'unknown')}")
        logger.info(f"Media converted: {data['data']['media_path']}")
        return data["data"]

    async def load_media(self, media_path: str):
        """加载预转换的媒体并播放"""
        if not self._http:
            raise RuntimeError("Not connected")

        resp = await self._http.post(
            f"{self.base_url}/load_custom_media",
            json={
                "sessionid": self.session_id,
                "media_path": media_path,
            },
        )
        data = self._parse(resp, "/load_custom_media")
        if data.get("code") != 0:
            logger.warning(f"load_custom_media error: {data}")
            raise LiveTalkingError(f"/load_custom_media: {data.get('msg') or data}")
        return data

    async def interrupt(self):
        """打断当前说话"""
        if not self._http:
            return
        resp = await self._http.post(
            f"{self.base_url}/interrupt_talk",
            json={"sessionid": self.session_id},
        )
        return self._parse(resp, "/interrupt_talk")

    async def is_speaking(self) -> bool:
        """查询数字人是否正在说话（轮询降级方案）"""
        if not self._http:
            return False
        try:
            resp = await self._http.post(
                f"{self.base_url}/is_speaking",
                json={"sessionid": self.session_id},
            )
            data = self._parse(resp, "/is_speaking")
            return data.get("data", False)
        except Exception:
            return False
