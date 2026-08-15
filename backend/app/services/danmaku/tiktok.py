###############################################################################
#  TiktokCollector — TikTok 直播弹幕采集
#
#  依赖 TikTokLive (https://github.com/isaackogan/TikTokLive)
#  通过 TikTokLiveClient 连接直播间 WebSocket，监听评论/礼物/关注/进场事件，
#  并转为统一的 DanmakuMessage 分发。
#
#  房间号即创作者的 unique_id（用户名，可带 @ 前缀）。
###############################################################################

import asyncio

from TikTokLive import TikTokLiveClient
from TikTokLive.events import (
    CommentEvent,
    GiftEvent,
    JoinEvent,
    FollowEvent,
    ConnectEvent,
)

from app.services.danmaku.base import BaseDanmakuCollector, DanmakuMessage
from app.utils.logger import logger


def _nickname(user) -> str:
    """从 TikTok 用户对象提取昵称，回退到 unique_id"""
    if user is None:
        return "未知"
    return getattr(user, "nickname", "") or getattr(user, "unique_id", "") or "未知"


class TiktokCollector(BaseDanmakuCollector):
    """TikTok 直播间弹幕采集器（基于 TikTokLiveClient）"""

    def __init__(self, room_id: str = ""):
        super().__init__()
        self._unique_id = room_id.lstrip("@")
        self._client: TikTokLiveClient | None = None
        self._task: asyncio.Task | None = None
        self._running = False

    # ── 事件处理器 ────────────────────────────────────────────────

    async def _on_connect(self, event):
        logger.info(
            f"TikTok collector connected to @{event.unique_id} (room {event.room_id})"
        )

    async def _on_comment(self, event):
        """处理评论 CommentEvent"""
        try:
            content = getattr(event, "comment", "") or getattr(event, "content", "") or ""
            if not content:
                return
            nickname = _nickname(getattr(event, "user", None))
            msg = DanmakuMessage(
                platform="tiktok",
                sender=nickname,
                content=str(content),
                msg_type="danmaku",
                raw_data={"user": nickname, "comment": str(content)},
            )
            logger.info(f"[TikTok弹幕] {nickname}: {content}")
            await self._dispatch(msg)
        except Exception as e:
            logger.warning(f"TikTok comment parse error: {e}")

    async def _on_gift(self, event):
        """处理礼物 GiftEvent（连击礼物只取最后一次）"""
        try:
            # 连击礼物会触发多次 GiftEvent，仅取最后一次（streaking=False）
            if getattr(event, "streaking", False):
                return
            nickname = _nickname(getattr(event, "user", None))
            gift = getattr(event, "gift", None)
            gift_name = getattr(gift, "name", "礼物") or "礼物"
            repeat = getattr(event, "repeat_count", 1) or 1
            msg = DanmakuMessage(
                platform="tiktok",
                sender=nickname,
                content=f"{gift_name} x{repeat}",
                msg_type="gift",
                raw_data={"user": nickname, "gift": gift_name, "count": repeat},
            )
            logger.info(f"[TikTok礼物] {nickname}: {gift_name} x{repeat}")
            await self._dispatch(msg)
        except Exception as e:
            logger.warning(f"TikTok gift parse error: {e}")

    async def _on_follow(self, event):
        """处理关注 FollowEvent"""
        try:
            nickname = _nickname(getattr(event, "user", None))
            msg = DanmakuMessage(
                platform="tiktok",
                sender=nickname,
                content="关注了直播间",
                msg_type="follow",
                raw_data={"user": nickname},
            )
            logger.info(f"[TikTok关注] {nickname}")
            await self._dispatch(msg)
        except Exception as e:
            logger.warning(f"TikTok follow parse error: {e}")

    async def _on_join(self, event):
        """处理进场 JoinEvent"""
        try:
            nickname = _nickname(getattr(event, "user", None))
            msg = DanmakuMessage(
                platform="tiktok",
                sender=nickname,
                content="进入了直播间",
                msg_type="enter",
                raw_data={"user": nickname},
            )
            logger.info(f"[TikTok进场] {nickname}")
            await self._dispatch(msg)
        except Exception as e:
            logger.warning(f"TikTok join parse error: {e}")

    # ── 连接管理 ──────────────────────────────────────────────────

    async def connect(self, room_id: str):
        """连接 TikTok 直播间（room_id 为创作者 unique_id）"""
        self._unique_id = room_id.lstrip("@")
        self._running = True
        self._task = asyncio.create_task(self._supervise())

    async def disconnect(self):
        """断开连接"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("TikTok collector disconnected")

    async def _supervise(self):
        """监督循环：连接 + 断线/直播结束后自动重连"""
        retry_delay = 1
        while self._running:
            client = TikTokLiveClient(unique_id="@" + self._unique_id)
            self._client = client

            client.add_listener(ConnectEvent, self._on_connect)
            client.add_listener(CommentEvent, self._on_comment)
            client.add_listener(GiftEvent, self._on_gift)
            client.add_listener(FollowEvent, self._on_follow)
            client.add_listener(JoinEvent, self._on_join)

            try:
                task = await client.start()
                logger.info(f"TikTok collector started for @{self._unique_id}")
                retry_delay = 1
                await task
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.warning(f"TikTok connection error: {e}")
            finally:
                if self._client is client:
                    self._client = None
                try:
                    await client.disconnect()
                except Exception:
                    pass

            if not self._running:
                break
            logger.info(f"TikTok reconnecting in {retry_delay}s...")
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 30)

        logger.info("TikTok supervise loop stopped")
