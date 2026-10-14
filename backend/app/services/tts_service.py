###############################################################################
#  TTSService — 文本合成（OpenAI 兼容 /v1/audio/speech）
#
#  调用格式（参考 audio.cpp 的 app/server/README.md）：
#    curl http://127.0.0.1:8080/v1/audio/speech \
#      -H 'Content-Type: application/json' \
#      -o out.wav \
#      -d '{"model": "indextts2", "input": "...", "voice": "edge"}'
#
#  音色：选中音色（voice 表）时，把其音频以 base64 内联进 voice_ref，
#  并带上参考文本 reference_text，由服务端做音色克隆：
#    "voice_ref": {"type": "base64", "data": "<base64 WAV>"}
#
#  音频落盘规则：temp_dir 下每天一个文件夹（YYYY-MM-DD），
#  每次合成前清理 retention_days 天前的文件夹。
###############################################################################

import base64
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

# /v1/audio/speech 的 voice_ref 解码后上限（超出只能按服务端路径传，本机传不了）
_MAX_VOICE_REF_BYTES = 5 * 1024 * 1024


class TTSService:
    """文本 → 音频合成（调用 OpenAI 兼容的 /v1/audio/speech 接口）"""

    def __init__(
        self,
        enabled: bool = False,
        base_url: str = "",
        model: str = "",
        voice_id: Optional[int] = None,
        temp_dir: str = "data/tts_cache",
        retention_days: int = 5,
    ):
        self.enabled = bool(enabled)
        # base_url 为完整接口地址（含 /v1/audio/speech）
        self.url = (base_url or "").rstrip("/")
        self.model = model
        # 选中的音色 id（voice 表）；直播界面切换时会被就地更新
        self.voice_id = voice_id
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
        if not self.url or not self.model:
            logger.warning("TTS 服务未配置完整（接口地址/model），跳过合成")
            return None

        self._cleanup_stale()

        payload = {"model": self.model, "input": text}
        payload.update(await self._load_voice_ref())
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

    async def _load_voice_ref(self) -> dict:
        """读取选中音色的音频，拼成 base64 的 voice_ref（附带参考文本）。

        未选音色、音色文件缺失或超过 base64 上限时返回 {}，
        由服务端使用它自己的默认音色。
        """
        if not self.voice_id:
            return {}

        from sqlalchemy import select
        from app.database import async_session
        from app.models import Voice

        try:
            async with async_session() as db:
                result = await db.execute(select(Voice).where(Voice.id == self.voice_id))
                voice = result.scalar_one_or_none()
        except Exception as e:
            logger.warning(f"读取音色失败（id={self.voice_id}）：{e}")
            return {}

        if voice is None or not voice.file_path or not os.path.isfile(voice.file_path):
            logger.warning(f"音色不可用（id={self.voice_id}），改用服务端默认音色")
            return {}

        with open(voice.file_path, "rb") as f:
            data = f.read()
        if len(data) > _MAX_VOICE_REF_BYTES:
            logger.warning(
                f"音色音频过大（{len(data)} 字节 > {_MAX_VOICE_REF_BYTES}），"
                "超出 base64 内联上限，改用服务端默认音色"
            )
            return {}

        ref: dict = {"voice_ref": {"type": "base64", "data": base64.b64encode(data).decode()}}
        if voice.ref_text:
            ref["reference_text"] = voice.ref_text
        return ref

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
