###############################################################################
#  ScriptManager — 话术选取（顺序 / 随机）
#
#  播放方式取自 AppSettings.script_play_mode：
#    sequential — 按 sort_order 顺序轮转，播到最后一条回到第一条
#    random     — 加权随机，优先少播过的，并避免最近 5 条重复
###############################################################################

import random
from datetime import datetime

from sqlalchemy import select

from app.models import AppSettings, Script
from app.services.play_queue import QueueItem
from app.utils.logger import logger


class ScriptManager:
    """话术库选取：顺序模式按列表顺序轮转，随机模式加权随机"""

    def __init__(self, db_session_factory):
        self._db_factory = db_session_factory
        self._recent_picks: list[int] = []
        self._max_recent = 5
        # 顺序模式游标：上一条播放的 script id，下次从它的下一条开始；
        # 仅存内存，进程重启后从头开始
        self._seq_last_id: int | None = None

    async def pick(self) -> QueueItem | None:
        """按当前播放方式取一条启用中的话术，转成队列项"""
        async with self._db_factory() as session:
            mode = await self._play_mode(session)
            scripts = await self._enabled_scripts(session)
            if not scripts:
                logger.warning("No active scripts available for auto-fill")
                return None

            if mode == "sequential":
                chosen = self._pick_sequential(scripts)
            else:
                chosen = self._pick_random(scripts)
            if chosen is None:
                return None

            chosen.play_count += 1
            chosen.last_used_at = datetime.now()
            await session.commit()

            self._seq_last_id = chosen.id

            item = QueueItem(
                type=chosen.type,
                content=chosen.content if chosen.type == "text" else (chosen.file_path or ""),
                source="script",
                level="low",
                metadata={"script_id": chosen.id, "title": chosen.title},
            )
            logger.info(
                f"Auto-fill picked script ({mode}): [{chosen.id}] {chosen.title}"
            )
            return item

    @staticmethod
    async def _play_mode(session) -> str:
        """读取播放方式；设置缺失或非法值都回退到随机"""
        settings = (
            await session.execute(select(AppSettings).limit(1))
        ).scalar_one_or_none()
        if settings and settings.script_play_mode == "sequential":
            return "sequential"
        return "random"

    @staticmethod
    async def _enabled_scripts(session) -> list[Script]:
        stmt = (
            select(Script)
            .where(Script.enabled == True)
            .order_by(Script.sort_order.asc(), Script.id.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    def _pick_sequential(self, scripts: list[Script]) -> Script:
        """按 sort_order 取下一条；游标对应的话术被删/停用则从头开始"""
        if self._seq_last_id is None:
            return scripts[0]
        index = next(
            (i for i, s in enumerate(scripts) if s.id == self._seq_last_id), None
        )
        if index is None:
            return scripts[0]
        return scripts[(index + 1) % len(scripts)]

    def _pick_random(self, scripts: list[Script]) -> Script:
        """加权随机：优先少播过的，最近播过的 5 条不参与候选"""
        candidates = [s for s in scripts if s.id not in self._recent_picks]
        if not candidates:
            candidates = scripts
            self._recent_picks.clear()

        max_play = max(s.play_count for s in candidates) + 2
        weights = [max_play - s.play_count for s in candidates]
        chosen = random.choices(candidates, weights=weights, k=1)[0]

        self._recent_picks.append(chosen.id)
        if len(self._recent_picks) > self._max_recent:
            self._recent_picks.pop(0)
        return chosen
