###############################################################################
#  Pydantic Schemas — Persona / Script / Knowledge / Events
###############################################################################

from pydantic import BaseModel, Field


# ── Persona ───────────────────────────────────────────────────────

class PersonaUpdate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    personality: str = Field(..., min_length=1)
    style: str = Field(..., min_length=1)
    knowledge_scope: str = Field(..., min_length=1)
    forbidden_topics: list[str] = Field(default_factory=list)


class PersonaResponse(BaseModel):
    id: int
    name: str
    personality: str
    style: str
    knowledge_scope: str
    forbidden_topics: list[str]
    updated_at: str | None = None


# ── Script ────────────────────────────────────────────────────────

class ScriptCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    type: str = Field(default="text", pattern="^(text|audio|video)$")
    content: str = Field(default="")
    tags: list[str] = Field(default_factory=list)


class ScriptUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    content: str | None = None
    # AI 泛化模板（用户可编辑后保存）
    generalized: str | None = None
    tags: list[str] | None = None
    enabled: bool | None = None


class ScriptReorder(BaseModel):
    """按新顺序排列的话术 id 列表（顺序模式按此轮转）"""
    ids: list[int] = Field(default_factory=list)


class ScriptResponse(BaseModel):
    id: int
    title: str
    type: str
    content: str
    generalized: str = ""
    file_path: str | None = None
    tags: list[str]
    enabled: bool
    sort_order: int = 0
    play_count: int
    last_used_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


# ── Voice ─────────────────────────────────────────────────────────

class VoiceUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    ref_text: str | None = None


class VoiceResponse(BaseModel):
    id: int
    name: str
    description: str
    ref_text: str
    file_path: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


# ── Knowledge ─────────────────────────────────────────────────────

class KnowledgeCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    content: str = Field(..., min_length=1)
    source_type: str = Field(default="text", pattern="^(text|file)$")


class KnowledgeResponse(BaseModel):
    id: int
    title: str
    content_preview: str
    source_type: str
    file_path: str | None = None
    chunk_count: int
    created_at: str | None = None


class KnowledgeQuery(BaseModel):
    """知识库问答测试请求"""
    query: str = Field(..., min_length=1, max_length=500)
    k: int = Field(default=3, ge=1, le=10)


# ── Events / Livestream ───────────────────────────────────────────

class DanmakuEvent(BaseModel):
    platform: str
    sender: str
    content: str
    timestamp: float
    msg_type: str = "danmaku"


class LivestreamStartRequest(BaseModel):
    room_id: str = Field(default="")
    # webrtc 模式传前端 offer 返回的 sessionid；其他 transport 留空（后端用 LiveTalking 预建的 "0"）
    # 云服务仅支持 webrtc，session_id 必填
    session_id: str = Field(default="")
    platform: str = Field(default="bilibili")
    # 会话的多角色列表，来自 offer 参数里的 multiavatar_config（前端同一份数据）
    # 用于随机形象与 LLM 角色路由；为空表示不做多角色切换
    multiavatar: list[dict] = Field(default_factory=list)


class LivestreamStatusResponse(BaseModel):
    running: bool = False
    room_id: str = ""
    session_id: str = ""
    queue_high_count: int = 0
    queue_low_count: int = 0
    queue_paused: bool = False
    danmaku_count: int = 0
    is_speaking: bool = False


class LivetalkingSession(BaseModel):
    sessionid: str
    model: str = ""
    speaking: bool = False
    avatar_id: str = ""
    transport: str = ""


class LivetalkingSessionsResponse(BaseModel):
    sessions: list[LivetalkingSession] = Field(default_factory=list)
