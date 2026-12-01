###############################################################################
#  ORM 模型 — Persona / Script / KnowledgeDocument
###############################################################################

import json
from datetime import datetime
from sqlalchemy import String, Text, Integer, Boolean, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


# ── Persona（单行配置）────────────────────────────────────────────

class Persona(Base):
    __tablename__ = "persona"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), default="小助手")
    personality: Mapped[str] = mapped_column(Text, default="热情友好")
    style: Mapped[str] = mapped_column(Text, default="轻松活泼")
    knowledge_scope: Mapped[str] = mapped_column(Text, default="日常闲聊")
    forbidden_topics: Mapped[str] = mapped_column(Text, default="[]")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    @property
    def forbidden_topics_list(self) -> list[str]:
        return json.loads(self.forbidden_topics) if self.forbidden_topics else []

    @forbidden_topics_list.setter
    def forbidden_topics_list(self, value: list[str]):
        self.forbidden_topics = json.dumps(value, ensure_ascii=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "personality": self.personality,
            "style": self.style,
            "knowledge_scope": self.knowledge_scope,
            "forbidden_topics": self.forbidden_topics_list,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    @classmethod
    def default_dict(cls) -> dict:
        """返回默认 Persona 属性；forbidden_topics 存 JSON 字符串（ORM 列是 Text 类型）"""
        return {
            "name": "小助手",
            "personality": "热情友好、耐心细致、幽默风趣",
            "style": "轻松活泼，喜欢用简短的句子，偶尔加入网络流行语",
            "knowledge_scope": "日常闲聊、生活百科、娱乐八卦",
            "forbidden_topics": "[]",
        }


# ── Script（话术）─────────────────────────────────────────────────

class Script(Base):
    __tablename__ = "script"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    type: Mapped[str] = mapped_column(String(20), default="text")
    content: Mapped[str] = mapped_column(Text, default="")
    # AI 泛化模板：{} 内 / 分割整句、[] 内 | 分割同义词；为空表示未泛化
    generalized: Mapped[str] = mapped_column(Text, default="")
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tags: Mapped[str] = mapped_column(Text, default="[]")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # 播放顺序：顺序模式按此升序轮转；随机模式也用它作为列表展示顺序
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    play_count: Mapped[int] = mapped_column(Integer, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    @property
    def tags_list(self) -> list[str]:
        return json.loads(self.tags) if self.tags else []

    @tags_list.setter
    def tags_list(self, value: list[str]):
        self.tags = json.dumps(value, ensure_ascii=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "type": self.type,
            "content": self.content,
            "generalized": self.generalized or "",
            "file_path": self.file_path,
            "tags": self.tags_list,
            "enabled": self.enabled,
            "sort_order": self.sort_order,
            "play_count": self.play_count,
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ── AppSettings（前端可配置的系统参数，单行）─────────────────────

class AppSettings(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    # 数字人服务模式：
    #   local — 直连本地 LiveTalking 引擎（无鉴权）
    #   cloud — 直连云服务（gin-vue-admin），接口走 /stream 前缀并带 x-token
    livetalking_mode: Mapped[str] = mapped_column(String(10), default="local")
    livetalking_base_url: Mapped[str] = mapped_column(String(300), default="http://127.0.0.1:8010")
    # 云服务 API 根地址（到 /api 为止，默认指向云平台）与访问 Token
    cloud_base_url: Mapped[str] = mapped_column(String(300), default="https://www.livetalking.top/api")
    cloud_token: Mapped[str] = mapped_column(String(1000), default="")
    # LiveTalking 输出方式，决定前端的连接方式：
    #   webrtc   — 前端直连 /offer 建 PeerConnection，说话事件走 datachannel
    #   其他     — 无浏览器连接（virtualcam/rtmp/rtcpush/livekit），说话事件走后端 SSE
    # 云服务仅支持 webrtc
    livetalking_transport: Mapped[str] = mapped_column(String(20), default="webrtc")
    llm_api_key: Mapped[str] = mapped_column(String(300), default="")
    llm_base_url: Mapped[str] = mapped_column(String(300), default="https://dashscope.aliyuncs.com/compatible-mode/v1")
    llm_model: Mapped[str] = mapped_column(String(100), default="qwen-plus")
    embedding_api_key: Mapped[str] = mapped_column(String(300), default="")
    embedding_base_url: Mapped[str] = mapped_column(String(300), default="https://dashscope.aliyuncs.com/compatible-mode/v1")
    embedding_model: Mapped[str] = mapped_column(String(100), default="text-embedding-v4")

    # ── TTS 本地服务 ──
    # 开启后，text 类型的队列项在入队时先调用 OpenAI 兼容接口合成为音频
    tts_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    tts_base_url: Mapped[str] = mapped_column(String(300), default="http://127.0.0.1:8080/v1/audio/speech")
    # 无默认值：由「获取」按钮从服务端 /v1/models 拉取
    tts_model: Mapped[str] = mapped_column(String(100), default="")
    # 选中音色的 id（voice 表）：合成时以其音频作为克隆参考；为空则用服务端默认音色
    tts_voice_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # 话术补位播放方式：
    #   sequential — 按 sort_order 顺序轮转
    #   random     — 加权随机（优先少播过的，避免短期重复）
    script_play_mode: Mapped[str] = mapped_column(String(10), default="random")

    def to_dict(self) -> dict:
        return {c.name: getattr(self, c.name) for c in self.__table__.columns
                if c.name not in ('id',)}

    @classmethod
    def defaults(cls) -> dict:
        return {
            "livetalking_mode": "local",
            "livetalking_base_url": "http://127.0.0.1:8010",
            "cloud_base_url": "https://www.livetalking.top/api",
            "cloud_token": "",
            "livetalking_transport": "webrtc",
            "llm_api_key": "",
            "llm_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "llm_model": "qwen-plus",
            "embedding_api_key": "",
            "embedding_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "embedding_model": "text-embedding-v4",
            "tts_enabled": False,
            "tts_base_url": "http://127.0.0.1:8080/v1/audio/speech",
            "tts_model": "",
            "script_play_mode": "random",
            # tts_voice_id 不在此列：它由直播界面的音色选择单独维护，
            # 放进来会被「保存配置」用旧值覆盖。
        }


# ── Voice（音色样本）─────────────────────────────────────────────

class Voice(Base):
    __tablename__ = "voice"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    # 参考文本：音频样本对应的文字内容（音色克隆用）
    ref_text: Mapped[str] = mapped_column(Text, default="")
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "ref_text": self.ref_text,
            "file_path": self.file_path,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ── KnowledgeDocument（知识库文档）────────────────────────────────

class KnowledgeDocument(Base):
    __tablename__ = "knowledge_document"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(300))
    content: Mapped[str] = mapped_column(Text, default="")
    source_type: Mapped[str] = mapped_column(String(20), default="text")
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    def to_dict(self) -> dict:
        c = self.content
        return {
            "id": self.id,
            "title": self.title,
            "content": c[:200] + "..." if len(c) > 200 else c,
            "source_type": self.source_type,
            "file_path": self.file_path,
            "chunk_count": self.chunk_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
