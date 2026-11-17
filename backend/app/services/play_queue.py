###############################################################################
#  PlayQueue — 两级优先级播放队列
#
#  规则:
#    - put_high(item): 追加到高优队列右端（弹幕/礼物/关注 → 同优先级 FIFO）
#    - put_low(item):  追加到低优队列右端（话术补位 → 同优先级 FIFO）
#    - get_next():     优先从高优取，高优空则取低优
#    - auto_fill:      低优队列 < min_size 时自动从话术库补位
###############################################################################

import asyncio
import collections
import uuid
from dataclasses import dataclass, field
from typing import Optional

from app.utils.logger import logger


@dataclass
class QueueItem:
    """播放队列项"""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    type: str = "text"       # "text" | "audio"
    content: str = ""        # 文字内容 或 音频路径
    source: str = "script"   # "script" | "danmaku" | "gift" | "follow"
    level: str = "low"       # "high" | "low"
    metadata: dict = field(default_factory=dict)  # {sender, original_message, script_id, ...}

    @property
    def preview(self) -> str:
        """队列展示用的正文。

        TTS 把 text 转成 audio 后 content 变成了音频路径，正文被挪到
        metadata["original_text"]；展示时应优先取原文，避免列表里冒出一串文件路径。
        """
        return self.metadata.get("original_text") or self.content


class PlayQueue:
    """线程安全的双 deque 优先播放队列"""

    def __init__(self, script_manager=None, tts=None):
        self._high = collections.deque()
        self._low = collections.deque()
        self._lock = asyncio.Lock()
        self._script_manager = script_manager
        self._tts = tts  # TTSService（可选，用于把 text 合成为音频）
        self._auto_fill_task: Optional[asyncio.Task] = None
        self._min_size = 2
        self._fill_interval = 3.0
        self._running = False
        # 暂停出队：当前这条播完后不再送下一条，直到 resume()
        # 开播时也先置为 True：用户点「继续/开始播放」后才开始送第一条
        self._paused = False
        self._on_change: Optional[callable] = None  # 队列变更回调

    def set_on_change(self, callback):
        """设置回调：每次入队/出队后自动调用 callback()"""
        self._on_change = callback

    async def _notify_change(self):
        if self._on_change:
            try:
                result = self._on_change()
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                pass

    # ── 入队 ──────────────────────────────────────────────────────

    async def put_high(self, item: QueueItem) -> bool:
        """高优先级入队（追加到高优队尾，同优先级 FIFO）。合成失败不入队，返回 False。"""
        item.level = "high"
        if not await self._maybe_tts(item):
            return False
        async with self._lock:
            self._high.append(item)
        logger.info(f"Queue put_high: [{item.source}] {item.content[:50]}... (high={len(self._high)}, low={len(self._low)})")
        await self._notify_change()
        return True

    async def put_low(self, item: QueueItem) -> bool:
        """低优先级入队（追加到低优队尾，同优先级 FIFO）。合成失败不入队，返回 False。"""
        item.level = "low"
        if not await self._maybe_tts(item):
            return False
        async with self._lock:
            self._low.append(item)
        logger.info(f"Queue put_low: [{item.source}] {item.content[:50]}... (high={len(self._high)}, low={len(self._low)})")
        await self._notify_change()
        return True

    async def _maybe_tts(self, item: QueueItem) -> bool:
        """若启用 TTS 本地服务且 item 为 text，则调用 TTS 接口转为音频路径。

        在加锁前执行，避免阻塞队列其它操作。
        返回 False 表示合成失败，调用方直接跳过该项、不加入队列；
        TTS 未启用时保持原 text 项不变，交给 LiveTalking 侧处理。
        """
        if item.type != "text" or not self._tts:
            return True
        if not getattr(self._tts, "enabled", True):
            return True
        path = await self._tts.synthesize(item.content)
        if not path:
            logger.warning(
                f"TTS 合成失败，跳过队列项: [{item.source}] {item.content[:50]}"
            )
            return False
        item.metadata["original_text"] = item.content
        item.type = "audio"
        item.content = path
        return True

    # ── 出队 ──────────────────────────────────────────────────────

    async def get_next(self) -> Optional[QueueItem]:
        """出队：优先高优，再低优（各自 FIFO）"""
        item = None
        async with self._lock:
            if self._high:
                item = self._high.popleft()
                logger.info(f"Queue pop from HIGH: [{item.source}] (high={len(self._high)}, low={len(self._low)})")
            elif self._low:
                item = self._low.popleft()
                logger.info(f"Queue pop from LOW: [{item.source}] (high={len(self._high)}, low={len(self._low)})")
        if item:
            await self._notify_change()
        return item

    # ── 暂停 / 继续 ───────────────────────────────────────────────

    @property
    def paused(self) -> bool:
        return self._paused

    def pause(self):
        """暂停出队：正在播的这条不受影响，播完后不再送下一条"""
        self._paused = True
        logger.info("PlayQueue paused")

    def resume(self):
        """恢复出队"""
        self._paused = False
        logger.info("PlayQueue resumed")

    # ── 队列信息 ──────────────────────────────────────────────────

    @property
    def high_length(self) -> int:
        return len(self._high)

    @property
    def low_length(self) -> int:
        return len(self._low)

    @property
    def total_length(self) -> int:
        return len(self._high) + len(self._low)

    async def snapshot(self) -> dict:
        """返回队列当前快照"""
        async with self._lock:
            return {
                "high": [self._item_view(i) for i in self._high],
                "low": [self._item_view(i) for i in self._low],
            }

    @staticmethod
    def _item_view(item: QueueItem) -> dict:
        """队列项的前端视图：content_preview 是正文，title 是来源标题"""
        return {
            "id": item.id,
            "type": item.type,
            "source": item.source,
            "title": item.metadata.get("title", ""),
            "content_preview": item.preview[:80],
            "level": item.level,
        }

    async def clear(self):
        """清空队列"""
        async with self._lock:
            self._high.clear()
            self._low.clear()

    # ── 自动补位 ──────────────────────────────────────────────────

    async def start_auto_fill(self, min_size: int = 2, interval: float = 3.0):
        """启动自动补位后台任务"""
        self._min_size = min_size
        self._fill_interval = interval
        self._running = True
        self._auto_fill_task = asyncio.create_task(self._auto_fill_loop())
        logger.info(f"Auto-fill started: min_size={min_size}, interval={interval}s")

    async def stop_auto_fill(self):
        """停止自动补位"""
        self._running = False
        if self._auto_fill_task:
            self._auto_fill_task.cancel()
            try:
                await self._auto_fill_task
            except asyncio.CancelledError:
                pass
            self._auto_fill_task = None
        logger.info("Auto-fill stopped")

    async def _auto_fill_loop(self):
        """后台循环：低优队列不足时自动从话术库补位"""
        while self._running:
            try:
                if self.low_length < self._min_size and self._script_manager:
                    script_item = await self._script_manager.pick()
                    if script_item:
                        await self.put_low(script_item)
            except Exception as e:
                logger.warning(f"Auto-fill error: {e}")
            await asyncio.sleep(self._fill_interval)

    def set_script_manager(self, script_manager):
        """设置话术管理器（延迟注入）"""
        self._script_manager = script_manager

    def set_tts(self, tts):
        """设置 TTS 服务（延迟注入，配置重载后更新）"""
        self._tts = tts
