###############################################################################
#  TTSService — 文本预合成（OpenAI 兼容 /v1/audio/speech）
#
#  调用格式（参考 docs/api.md）：
#    curl http://127.0.0.1:8080/v1/audio/speech \
#      -H 'Content-Type: application/json' \
#      -o out.wav \
#      -d '{"model": "indextts2", "input": "...", "voice": "edge"}'
#
#  音频落盘规则：temp_dir 下每天一个文件夹（YYYY-MM-DD），
#  每次合成前清理 retention_days 天前的文件夹。
###############################################################################

import os
import shutil
import uuid
from datetime import datetime, timedelta
from typing import Optional

import httpx

from app.utils.logger import logger

# Content-Type → 文件扩展名（默认 .wav）
_AUDIO_EXT = {
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/ogg": ".ogg",
    "audio/webm": ".webm",
    "audio/flac": ".flac",
}


class TTSService:
    """文本 → 音频预合成（调用 OpenAI 兼容的 /audio/speech 接口）"""

    def __init__(
        self,
        enabled: bool = False,
        base_url: str = "",
        model: str = "",
        voice: str = "",
        temp_dir: str = "data/tts_cache",
        retention_days: int = 5,
    ):
        self.enabled = bool(enabled)
        # base_url 为完整接口地址（含 /audio/speech）
        self.url = (base_url or "").rstrip("/")
        self.model = model
        self.voice = voice
        self.temp_dir = temp_dir
        self.retention_days = retention_days
        self._client: Optional[httpx.AsyncClient] = None
        self._last_cleanup_date: Optional[str] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
        self._client = None

    # ── 合成 ──────────────────────────────────────────────────────

    async def synthesize(self, text: str) -> Optional[str]:
        """将文本合成为音频，返回音频文件路径；失败或未开启返回 None。"""
        text = (text or "").strip()
        if not self.enabled or not text:
            return None
        if not self.url or not self.model or not self.voice:
            logger.warning("TTS config incomplete (base_url/model/voice), skip synthesis")
            return None

        self._cleanup_stale()

        payload = {"model": self.model, "input": text, "voice": self.voice}
        try:
            resp = await self._get_client().post(self.url, json=payload)
            resp.raise_for_status()
            audio = resp.content
            if not audio:
                logger.warning("TTS returned empty audio")
                return None
            return self._save(audio, resp.headers.get("content-type", ""))
        except Exception as e:
            logger.warning(f"TTS synthesis failed: {e}")
            return None

    # ── 落盘 / 清理 ───────────────────────────────────────────────

    def _save(self, audio: bytes, content_type: str) -> str:
        ext = _AUDIO_EXT.get(content_type.split(";")[0].strip(), ".wav")
        day = datetime.now().strftime("%Y-%m-%d")
        folder = os.path.join(self.temp_dir, day)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"{uuid.uuid4().hex}{ext}")
        with open(path, "wb") as f:
            f.write(audio)
        logger.info(f"TTS synthesized: {path} ({len(audio)} bytes)")
        return path

    def _cleanup_stale(self):
        """删除 retention_days 天前的日期文件夹（每天只执行一次）"""
        today = datetime.now().strftime("%Y-%m-%d")
        if self._last_cleanup_date == today:
            return
        self._last_cleanup_date = today

        if not os.path.isdir(self.temp_dir):
            return
        cutoff = datetime.now() - timedelta(days=self.retention_days)
        for name in os.listdir(self.temp_dir):
            path = os.path.join(self.temp_dir, name)
            if not os.path.isdir(path):
                continue
            try:
                d = datetime.strptime(name, "%Y-%m-%d")
            except ValueError:
                continue
            if d < cutoff:
                shutil.rmtree(path, ignore_errors=True)
                logger.info(f"Deleted stale TTS cache folder: {name}")
