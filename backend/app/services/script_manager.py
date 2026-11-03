###############################################################################
#  ScriptManager — 话术选取（顺序 / 随机）
#
#  播放方式取自 AppSettings.script_play_mode：
#    sequential — 按 sort_order 顺序轮转，播到最后一条回到第一条
#    random     — 加权随机，优先少播过的，并避免最近 5 条重复
###############################################################################

import random
import re
from datetime import datetime

from sqlalchemy import select

from app.models import AppSettings, Script
from app.services.play_queue import QueueItem
from app.utils.logger import logger

# 泛化模板语法：
#   {句子A/句子B}   → / 分割，随机取一句
#   [词1|词2|词3]   → | 分割，随机取一个词
_BRACE_RE = re.compile(r"\{([^{}]*)\}")
_BRACKET_RE = re.compile(r"\[([^\[\]]*)\]")


def _pick_option(options: str, delimiter: str) -> str:
    """从分组里随机取一项；没有分隔符时原样返回。

    LLM 偶尔会把两种语法的分隔符写反（{A|B} / [A/B]），主分隔符不存在时
    退回另一种，避免原样把 "A|B" 念出来。
    """
    if delimiter not in options:
        delimiter = "|" if delimiter == "/" else "/"
    parts = [p.strip() for p in options.split(delimiter)]
    parts = [p for p in parts if p]
    if not parts:
        return ""
    return random.choice(parts)


def resolve_template(text: str) -> str:
    """把泛化模板解析成一句具体话术；没有分组时原样返回。

    先解析同义词组 []，再解析整句组 {}：括号组可能嵌在整句选项里，
    先定词再选句，避免整句组按 / 切分时把括号里的 / 一起切开。
    """
    if not text:
        return ""

    def _bracket(match: re.Match) -> str:
        return _pick_option(match.group(1), "|")

    def _brace(match: re.Match) -> str:
        return _pick_option(match.group(1), "/")

    resolved = _BRACKET_RE.sub(_bracket, text)
    return _BRACE_RE.sub(_brace, resolved)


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

            # 文字话术优先用泛化模板，播放时每次解析出不同说法
            if chosen.type == "text":
                content = resolve_template(chosen.generalized or chosen.content)
            else:
                content = chosen.file_path or ""

            item = QueueItem(
                type=chosen.type,
                content=content,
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
