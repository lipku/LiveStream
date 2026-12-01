###############################################################################
#  API Routes — 所有 REST + WebSocket 路由
###############################################################################

import base64, os, re, uuid, json, asyncio, time

import httpx
from datetime import datetime

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models import Persona, Script, KnowledgeDocument, Voice
from app.services.script_manager import resolve_template
from app.schemas import (
    PersonaUpdate, PersonaResponse,
    ScriptCreate, ScriptUpdate, ScriptReorder, ScriptResponse,
    VoiceUpdate, VoiceResponse,
    KnowledgeCreate, KnowledgeResponse, KnowledgeQuery,
    LivestreamStartRequest, LivestreamStatusResponse,
)
from app.utils.logger import logger

router = APIRouter()
UPLOAD_DIR = "data/uploads"
# 音频话术可导入的扩展名（前端 ScriptManager.vue 的过滤白名单保持一致）
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".opus"}

# ═══════════════════════════════════════════════════════════════════
#  Persona
# ═══════════════════════════════════════════════════════════════════

async def _get_or_create_persona(db: AsyncSession) -> Persona:
    result = await db.execute(select(Persona).limit(1))
    persona = result.scalar_one_or_none()
    if persona is None:
        persona = Persona(**Persona.default_dict())
        db.add(persona)
        await db.commit()
        await db.refresh(persona)
        logger.info("Created default persona")
    return persona


@router.get("/api/persona", response_model=PersonaResponse, tags=["persona"])
async def get_persona(db: AsyncSession = Depends(get_db)):
    persona = await _get_or_create_persona(db)
    return PersonaResponse(**persona.to_dict())


@router.put("/api/persona", response_model=PersonaResponse, tags=["persona"])
async def update_persona(data: PersonaUpdate, db: AsyncSession = Depends(get_db)):
    persona = await _get_or_create_persona(db)
    persona.name = data.name
    persona.personality = data.personality
    persona.style = data.style
    persona.knowledge_scope = data.knowledge_scope
    persona.forbidden_topics_list = data.forbidden_topics
    await db.commit()
    await db.refresh(persona)
    logger.info(f"Persona updated: {persona.name}")
    return PersonaResponse(**persona.to_dict())


# ═══════════════════════════════════════════════════════════════════
#  Settings
# ═══════════════════════════════════════════════════════════════════

from app.models import AppSettings

# 这些配置变化时必须重建数字人客户端（模式 / 地址 / 传输 / 云 Token）
_LT_SETTING_KEYS = {
    "livetalking_mode",
    "livetalking_base_url",
    "livetalking_transport",
    "cloud_base_url",
    "cloud_token",
}


async def _get_settings(db: AsyncSession) -> AppSettings:
    result = await db.execute(select(AppSettings).limit(1))
    s = result.scalar_one_or_none()
    if s is None:
        s = AppSettings(**AppSettings.defaults())
        db.add(s)
        await db.commit()
        await db.refresh(s)
    return s


@router.get("/api/settings", tags=["settings"])
async def get_settings(db: AsyncSession = Depends(get_db)):
    s = await _get_settings(db)
    return {"code": 0, "data": s.to_dict()}


@router.put("/api/settings", tags=["settings"])
async def update_settings(data: dict, db: AsyncSession = Depends(get_db)):
    s = await _get_settings(db)
    allowed = set(AppSettings.defaults().keys())
    mode = data.get("livetalking_mode")
    if mode is not None and mode not in ("local", "cloud"):
        raise HTTPException(status_code=400, detail="livetalking_mode 只能是 local 或 cloud")

    # 数字人连接相关字段是否真的变了：只在变化时重建客户端，
    # 否则改个 LLM Key 也会把正在直播的会话绑定冲掉
    lt_changed = False
    for k, v in data.items():
        if k in allowed and v is not None:
            if k in _LT_SETTING_KEYS and getattr(s, k) != v:
                lt_changed = True
            setattr(s, k, v)
    await db.commit()

    # 重建客户端，避免出现「前端已切到云服务、后端仍在连本地引擎」的错配
    if lt_changed:
        from app.main import app
        from app.services.livetalking_client import create_lt_client

        app.state.lt_client = create_lt_client(
            base_url=s.livetalking_base_url,
            transport=s.livetalking_transport,
            mode=s.livetalking_mode,
            cloud_base_url=s.cloud_base_url,
            cloud_token=s.cloud_token,
            multiavatar_random=_settings.multiavatar_random,
        )
        logger.info(f"Digital human client rebuilt (mode={s.livetalking_mode})")

    logger.info("Settings updated")
    return {"code": 0, "data": s.to_dict()}


@router.post("/api/settings/reload", tags=["settings"])
async def reload_settings(db: AsyncSession = Depends(get_db)):
    """用 DB 中的最新配置重建 LLM 和 Embedding"""
    s = await _get_settings(db)
    # 同步到环境变量
    import os
    if s.llm_api_key:
        os.environ["OPENAI_API_KEY"] = s.llm_api_key
    if s.embedding_api_key:
        os.environ["EMBEDDING_API_KEY"] = s.embedding_api_key

    from app.main import app
    from app.services.llm_service import LLMService
    from app.services.livetalking_client import create_lt_client

    # 重建 LLM service（传入 DB 中的最新配置）
    persona = await _get_or_create_persona(db)
    new_llm = LLMService(
        persona.to_dict(),
        llm_api_key=s.llm_api_key,
        llm_base_url=s.llm_base_url,
        llm_model=s.llm_model,
        embedding_api_key=s.embedding_api_key,
        embedding_base_url=s.embedding_base_url,
        embedding_model=s.embedding_model,
    )
    try:
        await new_llm.init_knowledge_base()
    except Exception as e:
        logger.warning(f"Knowledge base re-init skipped: {e}")
    app.state.llm_service = new_llm

    # 重建数字人客户端（模式 / 地址 / Token / transport 决定接口前缀与播放事件来源）
    app.state.lt_client = create_lt_client(
        base_url=s.livetalking_base_url,
        transport=s.livetalking_transport,
        mode=s.livetalking_mode,
        cloud_base_url=s.cloud_base_url,
        cloud_token=s.cloud_token,
        multiavatar_random=_settings.multiavatar_random,
    )

    # 重建 TTS service
    from app.services.tts_service import TTSService
    if app.state.tts_service:
        await app.state.tts_service.close()
    app.state.tts_service = TTSService(
        enabled=s.tts_enabled,
        base_url=s.tts_base_url,
        model=s.tts_model,
        voice_id=s.tts_voice_id,
        temp_dir=_settings.tts_temp_dir,
        retention_days=_settings.tts_retention_days,
    )
    # 同步到已存在的播放队列
    if app.state.play_queue:
        app.state.play_queue.set_tts(app.state.tts_service)

    logger.info("Settings reloaded")
    return {"code": 0, "msg": "ok"}


# 测试请求超时（秒）+ 重试次数。
# 最坏耗时 ≈ _TEST_TIMEOUT * (1 + _TEST_RETRIES)，需明显小于前端 axios 的 30s 超时，
# 否则前端只会拿到一个没有信息的超时错误。
_TEST_TIMEOUT = 10.0
_TEST_RETRIES = 1


def _short_error(e: Exception, limit: int = 300) -> str:
    """把异常压成一行错误信息，超长截断（SDK 异常常带大段响应体）"""
    text = " ".join(str(e).split())
    return text[:limit] + "..." if len(text) > limit else text


def _pick(payload: dict, key: str, saved: str) -> str:
    """取测试用的配置值。

    请求体带了该字段就用它（即使是空字符串，说明用户主动清空了 → 按未配置处理），
    只有请求体完全没带这个字段时才回落到 DB 中已保存的值。
    """
    if payload.get(key) is not None:
        return str(payload[key]).strip()
    return (saved or "").strip()


def _extract_model_ids(body) -> list[str]:
    """从各种 OpenAI 兼容 /models 响应里提取模型 id。

    兼容：
      {"data": [{"id": "..."}]}
      {"data": ["..."]}
      {"models": [...]}
      {"data": {"models": [...]}}
      裸数组 [...]
    """
    entries = body
    if isinstance(body, dict):
        entries = body.get("data")
        if entries is None:
            entries = body.get("models")
        if isinstance(entries, dict):
            entries = entries.get("models") or entries.get("data") or []
    if not isinstance(entries, list):
        return []

    ids: set[str] = set()
    for item in entries:
        if isinstance(item, str):
            value = item
        elif isinstance(item, dict):
            value = item.get("id") or item.get("name") or item.get("model")
        else:
            value = None
        if isinstance(value, str) and value.strip():
            ids.add(value.strip())
    return sorted(ids)


async def _list_provider_models(api_key: str, base_url: str, mode: str) -> dict:
    """用 OpenAI 兼容的 GET /models 拉取供应商模型列表。

    不依赖 OpenAI SDK 的强类型解析：不同网关的 /models 结构不完全一致
    （data 里可能是字符串、字段名不同、Base URL 少了 /v1 会重定向到网页），
    直接请求并宽松解析，报错信息也更可读。

    mode="llm"       过滤掉 embedding / rerank 类模型
    mode="embedding" 只保留 embedding 类模型；DashScope 的 /models 有时
                     不返回向量模型，此时回退到常用列表
    """
    if not base_url:
        return {"ok": False, "models": [], "message": "未配置 Base URL"}
    if not api_key:
        return {"ok": False, "models": [], "message": "未配置 API Key"}

    url = base_url.rstrip("/") + "/models"
    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=_TEST_TIMEOUT, follow_redirects=False) as client:
            resp = await client.get(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Accept": "application/json",
                },
            )
    except Exception as e:
        ms = int((time.perf_counter() - start) * 1000)
        logger.warning(f"List {mode} models failed: {e}")
        return {"ok": False, "models": [], "message": f"获取模型失败（{ms} ms）：{_short_error(e)}"}

    ms = int((time.perf_counter() - start) * 1000)

    # 少了 /v1 或地址写错时，常见表现是重定向到官网 HTML
    if 300 <= resp.status_code < 400:
        location = resp.headers.get("location", "")
        logger.warning(f"List {mode} models redirected: {url} -> {location}")
        return {"ok": False, "models": [], "message": (
            f"获取模型失败：{url} 返回 {resp.status_code} 重定向到 "
            f"{location or '(未知地址)'}。请检查 Base URL，OpenAI 兼容地址通常以 /v1 结尾"
        )}

    if resp.status_code >= 400:
        detail = " ".join(resp.text.split())[:300]
        logger.warning(f"List {mode} models HTTP {resp.status_code}: {detail}")
        return {"ok": False, "models": [], "message": (
            f"获取模型失败（HTTP {resp.status_code}）：{detail or url}"
        )}

    try:
        body = resp.json()
    except ValueError:
        ctype = resp.headers.get("content-type", "未知类型")
        logger.warning(f"List {mode} models non-JSON response: {url} ({ctype})")
        return {"ok": False, "models": [], "message": (
            f"获取模型失败：{url} 返回的不是 JSON（{ctype}），请检查 Base URL"
        )}

    ids = _extract_model_ids(body)
    note = ""
    if mode == "embedding":
        ids = [i for i in ids if "embed" in i.lower()]
        if not ids and "dashscope" in base_url.lower():
            ids = ["text-embedding-v4", "text-embedding-v3"]
            note = "；接口未返回 Embedding 模型，已回退到常用列表"
    else:
        ids = [i for i in ids if "embed" not in i.lower() and "rerank" not in i.lower()]

    if not ids:
        return {"ok": False, "models": [], "message": "接口未返回可用的模型，可手动输入"}

    logger.info(f"List {mode} models ok: {len(ids)} models from {base_url}")
    return {
        "ok": True,
        "models": ids,
        "count": len(ids),
        "message": f"获取成功（{ms} ms），共 {len(ids)} 个模型{note}",
    }


@router.post("/api/settings/list-llm-models", tags=["settings"])
async def list_llm_models(data: dict | None = None, db: AsyncSession = Depends(get_db)):
    """「获取模型」：用表单当前的 Key / Base URL 拉取 LLM 模型列表"""
    s = await _get_settings(db)
    payload = data or {}
    api_key = _pick(payload, "llm_api_key", s.llm_api_key)
    base_url = _pick(payload, "llm_base_url", s.llm_base_url)
    return {"code": 0, "data": await _list_provider_models(api_key, base_url, "llm")}


@router.post("/api/settings/list-embedding-models", tags=["settings"])
async def list_embedding_models(data: dict | None = None, db: AsyncSession = Depends(get_db)):
    """「获取模型」：用表单当前的 Key / Base URL 拉取 Embedding 模型列表"""
    s = await _get_settings(db)
    payload = data or {}
    api_key = _pick(payload, "embedding_api_key", s.embedding_api_key)
    base_url = _pick(payload, "embedding_base_url", s.embedding_base_url)
    return {"code": 0, "data": await _list_provider_models(api_key, base_url, "embedding")}


@router.post("/api/settings/test-llm", tags=["settings"])
async def test_llm(data: dict | None = None, db: AsyncSession = Depends(get_db)):
    """测试 LLM 连通性：用当前表单值（未保存也可）发一次最小对话请求"""
    s = await _get_settings(db)
    payload = data or {}
    api_key = _pick(payload, "llm_api_key", s.llm_api_key)
    base_url = _pick(payload, "llm_base_url", s.llm_base_url)
    model = _pick(payload, "llm_model", s.llm_model)

    if not api_key:
        return {"code": 0, "data": {"ok": False, "message": "未配置 API Key"}}
    if not model:
        return {"code": 0, "data": {"ok": False, "message": "未配置 Model"}}

    from openai import AsyncOpenAI

    start = time.perf_counter()
    client = AsyncOpenAI(api_key=api_key, base_url=base_url or None,
                         timeout=_TEST_TIMEOUT, max_retries=_TEST_RETRIES)
    try:
        resp = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "你好，请回复一个字确认收到。"}],
            max_tokens=16,
            temperature=0.0,
        )
        reply = (resp.choices[0].message.content or "").strip()
        ms = int((time.perf_counter() - start) * 1000)
        logger.info(f"LLM test ok: model={model} {ms}ms")
        return {"code": 0, "data": {
            "ok": True,
            "latency_ms": ms,
            "model": model,
            "message": f"连接成功（{ms} ms）模型响应：{reply or '（空回复）'}",
        }}
    except Exception as e:
        ms = int((time.perf_counter() - start) * 1000)
        logger.warning(f"LLM test failed: {e}")
        return {"code": 0, "data": {
            "ok": False,
            "latency_ms": ms,
            "model": model,
            "message": f"连接失败（{ms} ms）：{_short_error(e)}",
        }}
    finally:
        await client.close()


@router.post("/api/settings/test-embedding", tags=["settings"])
async def test_embedding(data: dict | None = None, db: AsyncSession = Depends(get_db)):
    """测试 Embedding 连通性：用当前表单值（未保存也可）请求一次向量"""
    s = await _get_settings(db)
    payload = data or {}
    api_key = _pick(payload, "embedding_api_key", s.embedding_api_key)
    base_url = _pick(payload, "embedding_base_url", s.embedding_base_url)
    model = _pick(payload, "embedding_model", s.embedding_model)

    if not api_key:
        return {"code": 0, "data": {"ok": False, "message": "未配置 API Key"}}
    if not model:
        return {"code": 0, "data": {"ok": False, "message": "未配置 Model"}}

    from openai import AsyncOpenAI

    start = time.perf_counter()
    client = AsyncOpenAI(api_key=api_key, base_url=base_url or None,
                         timeout=_TEST_TIMEOUT, max_retries=_TEST_RETRIES)
    try:
        resp = await client.embeddings.create(model=model, input=["连通性测试"])
        dim = len(resp.data[0].embedding)
        ms = int((time.perf_counter() - start) * 1000)
        logger.info(f"Embedding test ok: model={model} dim={dim} {ms}ms")
        return {"code": 0, "data": {
            "ok": True,
            "latency_ms": ms,
            "model": model,
            "message": f"连接成功（{ms} ms），向量维度 {dim}",
        }}
    except Exception as e:
        ms = int((time.perf_counter() - start) * 1000)
        logger.warning(f"Embedding test failed: {e}")
        return {"code": 0, "data": {
            "ok": False,
            "latency_ms": ms,
            "model": model,
            "message": f"连接失败（{ms} ms）：{_short_error(e)}",
        }}
    finally:
        await client.close()


# ── TTS 本地服务（OpenAI 兼容 /v1/audio/speech）─────────────────────

# 合成测试的超时：首次请求服务端可能要加载模型，比 LLM 测试宽松一些，
# 但仍需小于前端 axios 的 30s 超时。
_TTS_TEST_TIMEOUT = 20.0

# 测试用参考音频上限：与 TTSService 的 voice_ref base64 内联上限保持一致。
# audio.cpp 的 inline voice_ref 只接受 WAV。
_TTS_TEST_REF_MAX_BYTES = 5 * 1024 * 1024


def _tts_models_url(base_url: str) -> str:
    """由 /v1/audio/speech 形式的接口地址推出同服务的 /v1/models 地址"""
    url = (base_url or "").strip().rstrip("/")
    if not url:
        return ""
    if url.endswith("/audio/speech"):
        url = url[: -len("/audio/speech")]
    if url.endswith("/v1"):
        return url + "/models"
    idx = url.find("/v1/")
    if idx >= 0:
        return url[:idx] + "/v1/models"
    # 地址里没有 /v1，按 OpenAI 兼容约定补上
    return url + "/v1/models"


@router.post("/api/settings/list-tts-models", tags=["settings"])
async def list_tts_models(data: dict | None = None, db: AsyncSession = Depends(get_db)):
    """「获取」按钮：调用 TTS 服务的 /v1/models，取返回的第一个 model id"""
    s = await _get_settings(db)
    base_url = _pick(data or {}, "tts_base_url", s.tts_base_url)
    url = _tts_models_url(base_url)
    if not url:
        return {"code": 0, "data": {"ok": False, "message": "未配置接口地址"}}

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=_TTS_TEST_TIMEOUT) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            body = resp.json()
    except Exception as e:
        ms = int((time.perf_counter() - start) * 1000)
        logger.warning(f"TTS list models failed: {e}")
        return {"code": 0, "data": {
            "ok": False,
            "message": f"获取失败（{ms} ms，{url}）：{_short_error(e)}",
        }}

    # OpenAI 风格为 {"object": "list", "data": [{"id": ...}, ...]}，也兼容裸数组
    items = body.get("data") if isinstance(body, dict) else body
    if not isinstance(items, list):
        items = []

    first = ""
    for it in items:
        if isinstance(it, dict) and it.get("id"):
            first = str(it["id"]).strip()
        elif isinstance(it, str) and it.strip():
            first = it.strip()
        if first:
            break

    ms = int((time.perf_counter() - start) * 1000)
    if not first:
        logger.warning(f"TTS list models empty: {url} -> {body}")
        return {"code": 0, "data": {
            "ok": False,
            "message": f"接口未返回任何 model（{ms} ms，{url}）",
        }}

    logger.info(f"TTS list models ok: {first} ({len(items)} 个，{ms} ms)")
    return {"code": 0, "data": {
        "ok": True,
        "model": first,
        "count": len(items),
        "message": f"获取成功（{ms} ms），共 {len(items)} 个 model，已填入 {first}",
    }}


@router.post("/api/settings/test-tts", tags=["settings"])
async def test_tts(
    tts_base_url: str = Form(default=""),
    tts_model: str = Form(default=""),
    reference_text: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
):
    """测试语音合成：用用户上传的参考音频（wav）做一次音色克隆合成。

    audio.cpp 的 inline voice_ref 只接受 WAV，所以这里也限定 wav 且限制
    在 5 MB 内；不再使用固定的 edgetts 音色。
    """
    s = await _get_settings(db)
    base_url = (tts_base_url or "").strip() or (s.tts_base_url or "").strip()
    model = (tts_model or "").strip() or (s.tts_model or "").strip()

    if not base_url:
        return {"code": 0, "data": {"ok": False, "message": "未配置接口地址"}}
    if not model:
        return {"code": 0, "data": {"ok": False, "message": "未配置 TTS Model，请先点「获取」"}}
    if file is None or not file.filename:
        return {"code": 0, "data": {"ok": False, "message": "请先选择测试用的参考音频（wav）"}}

    ext = os.path.splitext(file.filename)[1].lower()
    if ext != ".wav":
        return {"code": 0, "data": {"ok": False, "message": "测试参考音频只支持 wav 格式"}}

    content = await file.read()
    if not content:
        return {"code": 0, "data": {"ok": False, "message": "参考音频是空文件"}}
    if len(content) > _TTS_TEST_REF_MAX_BYTES:
        limit_mb = _TTS_TEST_REF_MAX_BYTES // (1024 * 1024)
        return {"code": 0, "data": {
            "ok": False,
            "message": f"参考音频过大（{len(content) // 1024} KB），请控制在 {limit_mb} MB 以内",
        }}

    body = {
        "model": model,
        "input": "你好，这是一次语音合成测试。",
        "voice_ref": {
            "type": "base64",
            "data": base64.b64encode(content).decode(),
        },
    }
    if reference_text.strip():
        body["reference_text"] = reference_text.strip()

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=_TTS_TEST_TIMEOUT) as client:
            resp = await client.post(base_url, json=body)
            resp.raise_for_status()
            audio = resp.content
    except Exception as e:
        ms = int((time.perf_counter() - start) * 1000)
        logger.warning(f"TTS test failed: {e}")
        return {"code": 0, "data": {
            "ok": False,
            "latency_ms": ms,
            "model": model,
            "message": f"合成失败（{ms} ms）：{_short_error(e)}",
        }}

    ms = int((time.perf_counter() - start) * 1000)
    if not audio:
        logger.warning("TTS test returned empty audio")
        return {"code": 0, "data": {
            "ok": False,
            "latency_ms": ms,
            "model": model,
            "message": f"接口返回了空音频（{ms} ms）",
        }}

    logger.info(
        f"TTS test ok: model={model} ref={file.filename} "
        f"{len(audio)} bytes {ms}ms"
    )
    return {"code": 0, "data": {
        "ok": True,
        "latency_ms": ms,
        "model": model,
        "message": f"合成成功（{ms} ms），返回 {len(audio)} 字节音频（参考音频：{file.filename}）",
    }}


@router.put("/api/settings/tts-voice", tags=["settings"])
async def set_tts_voice(data: dict, db: AsyncSession = Depends(get_db)):
    """设置直播使用的音色（voice 表 id）；传 null 表示用服务端默认音色。

    单独一个接口而不并入 PUT /api/settings：它由直播界面维护，
    并入后会被「保存配置」的旧表单值覆盖。
    """
    s = await _get_settings(db)
    voice_id = data.get("voice_id")
    if voice_id is not None:
        try:
            voice_id = int(voice_id)
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="voice_id 必须是整数或 null")
        exists = (await db.execute(select(Voice.id).where(Voice.id == voice_id))).scalar_one_or_none()
        if exists is None:
            raise HTTPException(status_code=404, detail="音色不存在")

    s.tts_voice_id = voice_id
    await db.commit()

    # 立即对正在运行的 TTS 服务生效，无需重启
    from app.main import app
    if getattr(app.state, "tts_service", None):
        app.state.tts_service.voice_id = voice_id

    logger.info(f"TTS voice updated: {voice_id}")
    return {"code": 0, "data": {"voice_id": voice_id}}


# ═══════════════════════════════════════════════════════════════════
#  Scripts
# ═══════════════════════════════════════════════════════════════════

def _audio_title(filename: str) -> str:
    """从上传文件名生成话术标题：去掉目录与扩展名，截断到模型上限。"""
    base = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    stem = os.path.splitext(base)[0].strip()
    return stem[:200]


def _natural_key(text: str) -> list:
    """自然排序 key：文件名的数字段按数值比较（01 < 2 < 10）。"""
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", text)]


@router.get("/api/scripts", response_model=list[ScriptResponse], tags=["scripts"])
async def list_scripts(
    enabled_only: bool = False,
    type_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Script)
    if enabled_only:
        stmt = stmt.where(Script.enabled == True)
    if type_filter:
        stmt = stmt.where(Script.type == type_filter)
    # 顺序模式依赖 sort_order 轮转，列表也按同一顺序展示
    stmt = stmt.order_by(Script.sort_order.asc(), Script.id.asc())
    result = await db.execute(stmt)
    return [ScriptResponse(**s.to_dict()) for s in result.scalars().all()]


@router.post("/api/scripts", response_model=ScriptResponse, tags=["scripts"])
async def create_script(data: ScriptCreate, db: AsyncSession = Depends(get_db)):
    # 新话术追加到队尾
    max_order = (await db.execute(select(func.max(Script.sort_order)))).scalar() or 0
    script = Script(
        title=data.title,
        type=data.type,
        content=data.content,
        tags_list=data.tags,
        sort_order=max_order + 1,
    )
    db.add(script)
    await db.commit()
    await db.refresh(script)
    logger.info(f"Script created: {script.title}")
    return ScriptResponse(**script.to_dict())


@router.post("/api/scripts/reorder", tags=["scripts"])
async def reorder_scripts(data: ScriptReorder, db: AsyncSession = Depends(get_db)):
    """按传入的 id 顺序重排话术（前端上移/下移后整表提交）"""
    if len(set(data.ids)) != len(data.ids):
        raise HTTPException(status_code=422, detail="ids 不能重复")

    result = await db.execute(select(Script))
    by_id = {s.id: s for s in result.scalars().all()}
    unknown = [i for i in data.ids if i not in by_id]
    if unknown:
        raise HTTPException(status_code=404, detail=f"话术不存在: {unknown}")

    for index, script_id in enumerate(data.ids):
        by_id[script_id].sort_order = index + 1
    await db.commit()
    logger.info(f"Scripts reordered: {data.ids}")
    return {"code": 0, "msg": "ok"}


@router.put("/api/scripts/{script_id}", response_model=ScriptResponse, tags=["scripts"])
async def update_script(script_id: int, data: ScriptUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")
    if data.title is not None:
        script.title = data.title
    if data.content is not None:
        script.content = data.content
    if data.generalized is not None:
        script.generalized = data.generalized
    if data.tags is not None:
        script.tags_list = data.tags
    if data.enabled is not None:
        script.enabled = data.enabled
    await db.commit()
    await db.refresh(script)
    return ScriptResponse(**script.to_dict())


@router.post("/api/scripts/{script_id}/generalize", tags=["scripts"])
async def generalize_script(script_id: int, db: AsyncSession = Depends(get_db)):
    """AI 泛化：把文字话术改写成变量模板并保存。

    返回若干条解析示例，方便用户直接看到播放时会是什么样子。
    """
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")
    if script.type != "text":
        raise HTTPException(status_code=400, detail="仅文字话术支持 AI 泛化")
    if not script.content.strip():
        raise HTTPException(status_code=400, detail="话术内容为空，无法泛化")

    template = await _get_llm_service().generalize_script(script.content)
    if not template:
        raise HTTPException(status_code=400, detail="LLM 未配置或调用失败，请先在设置中填写 API Key")

    script.generalized = template
    await db.commit()
    await db.refresh(script)
    logger.info(f"Script generalized: [{script.id}] {script.title}")

    return {
        "code": 0,
        "script": ScriptResponse(**script.to_dict()),
        "samples": [resolve_template(template) for _ in range(3)],
    }


@router.delete("/api/scripts/{script_id}", tags=["scripts"])
async def delete_script(script_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")
    # 删除关联文件
    if script.file_path and os.path.isfile(script.file_path):
        try:
            os.remove(script.file_path)
        except Exception as e:
            logger.warning(f"Failed to delete script file: {e}")
    await db.delete(script)
    await db.commit()
    return {"code": 0, "msg": "ok"}


@router.post("/api/scripts/{script_id}/toggle", tags=["scripts"])
async def toggle_script(script_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")
    script.enabled = not script.enabled
    await db.commit()
    return {"code": 0, "enabled": script.enabled}


@router.post("/api/scripts/upload-file", tags=["scripts"])
async def upload_file(
    script_id: int = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")

    content = await file.read()
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    if script.type == "video":
        # 云服务没有 convert_custom_media / load_custom_media，视频话术不可用
        s = await _get_settings(db)
        if s.livetalking_mode == "cloud":
            raise HTTPException(
                status_code=400,
                detail="云服务不支持视频话术，请改用文字或音频话术",
            )

        # 视频：先存本地，再调 LiveTalking convert_custom_media 转换
        ext = os.path.splitext(file.filename or "video.mp4")[1]
        local_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}{ext}")
        with open(local_path, "wb") as f:
            f.write(content)

        from app.services.livetalking_client import create_lt_client
        from app.main import app as main_app
        lt = main_app.state.lt_client or create_lt_client(
            base_url=_settings.livetalking_base_url,
            transport=s.livetalking_transport,
            mode=s.livetalking_mode,
            cloud_base_url=s.cloud_base_url,
            cloud_token=s.cloud_token,
            multiavatar_random=_settings.multiavatar_random,
        )
        result_data = await lt.convert_media(local_path)
        script.file_path = result_data["media_path"]  # 存 media_path，不是本地路径
        # 转换完成后删除本地临时视频文件
        try:
            os.remove(local_path)
        except Exception as e:
            logger.warning(f"Failed to remove temp video: {e}")
    else:
        ext = os.path.splitext(file.filename or "audio.wav")[1]
        local_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}{ext}")
        with open(local_path, "wb") as f:
            f.write(content)
        script.file_path = local_path

    await db.commit()
    await db.refresh(script)
    return {"code": 0, "file_path": script.file_path}


@router.post("/api/scripts/import-audio", tags=["scripts"])
async def import_audio_scripts(
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
):
    """批量导入音频话术：标题取文件名（去扩展名），按文件名自然排序追加到末尾。

    单个文件失败（格式不支持 / 空文件）只跳过该文件，不影响同批其他文件；
    文件先落盘、再建话术，避免出现「有话术行但没有音频文件」的脏数据。
    """
    if not files:
        raise HTTPException(status_code=400, detail="请选择要导入的音频文件")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    max_order = (await db.execute(select(func.max(Script.sort_order)))).scalar() or 0

    imported = 0
    saved_paths: list[str] = []
    failed: list[dict] = []

    # 前端已按文件名排序；这里再排一次，保证直接调用接口时顺序也稳定
    for upload in sorted(files, key=lambda f: _natural_key(_audio_title(f.filename or ""))):
        raw_name = upload.filename or ""
        base = raw_name.replace("\\", "/").rsplit("/", 1)[-1]
        ext = os.path.splitext(base)[1].lower()
        title = _audio_title(raw_name)

        if ext not in AUDIO_EXTS:
            failed.append({"file": raw_name or "（未命名）", "reason": "不支持的音频格式"})
            await upload.close()
            continue
        if not title:
            failed.append({"file": raw_name, "reason": "文件名为空"})
            await upload.close()
            continue

        try:
            content = await upload.read()
        except Exception as exc:
            logger.warning(f"Failed to read imported audio {raw_name!r}: {exc}")
            failed.append({"file": raw_name, "reason": "读取文件失败"})
            await upload.close()
            continue
        await upload.close()

        if not content:
            failed.append({"file": raw_name, "reason": "空文件"})
            continue

        local_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}{ext}")
        try:
            with open(local_path, "wb") as f:
                f.write(content)
        except OSError as exc:
            logger.warning(f"Failed to save imported audio {raw_name!r}: {exc}")
            try:
                os.remove(local_path)  # 清掉可能写了一半的文件
            except OSError:
                pass
            failed.append({"file": raw_name, "reason": "保存文件失败"})
            continue

        imported += 1
        saved_paths.append(local_path)
        db.add(Script(
            title=title,
            type="audio",
            content="",
            tags_list=[],
            file_path=local_path,
            sort_order=max_order + imported,
        ))

    try:
        await db.commit()
    except Exception as exc:
        # 批量入库失败：回滚并清掉已落盘的文件，避免留下孤儿文件
        await db.rollback()
        for path in saved_paths:
            try:
                os.remove(path)
            except OSError:
                pass
        logger.error(f"Batch audio import commit failed: {exc}")
        raise HTTPException(status_code=500, detail="批量导入失败，请重试")

    logger.info(f"Imported {imported} audio scripts, skipped {len(failed)}")
    return {"code": 0, "total": len(files), "imported": imported, "failed": failed}


@router.get("/api/scripts/{script_id}/file", tags=["scripts"])
async def get_script_file(script_id: int, db: AsyncSession = Depends(get_db)):
    """返回话术的音频文件，供前端试听（浏览器 audio 直接引用）。

    只服务上传目录内的文件：视频话术存的是 LiveTalking 上的 customvideo 路径，
    不在本机、也不是可直接播放的视频文件。
    """
    result = await db.execute(select(Script).where(Script.id == script_id))
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="话术不存在")
    if not script.file_path:
        raise HTTPException(status_code=404, detail="该话术还没有音频文件")

    path = os.path.abspath(script.file_path)
    upload_root = os.path.abspath(UPLOAD_DIR)
    if not path.startswith(upload_root + os.sep):
        raise HTTPException(status_code=403, detail="该话术的文件不在本机上传目录内")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="音频文件不存在")

    return FileResponse(path)


# ═══════════════════════════════════════════════════════════════════
#  Voices（音色样本）
# ═══════════════════════════════════════════════════════════════════

@router.get("/api/voices", response_model=list[VoiceResponse], tags=["voices"])
async def list_voices(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Voice).order_by(Voice.created_at.desc()))
    return [VoiceResponse(**v.to_dict()) for v in result.scalars().all()]


@router.post("/api/voices", response_model=VoiceResponse, tags=["voices"])
async def create_voice(
    name: str = Form(...),
    description: str = Form(default=""),
    ref_text: str = Form(default=""),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """新增音色：音频文件随创建一并上传，之后不再单独上传。仅支持 wav。"""
    name = name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="音色名称不能为空")

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext != ".wav":
        raise HTTPException(status_code=422, detail="只支持 wav 格式的音频文件")

    content = await file.read()
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    local_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}{ext}")
    with open(local_path, "wb") as f:
        f.write(content)

    voice = Voice(name=name, description=description, ref_text=ref_text, file_path=local_path)
    db.add(voice)
    await db.commit()
    await db.refresh(voice)
    logger.info(f"Voice created: {voice.name}")
    return VoiceResponse(**voice.to_dict())


@router.put("/api/voices/{voice_id}", response_model=VoiceResponse, tags=["voices"])
async def update_voice(voice_id: int, data: VoiceUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Voice).where(Voice.id == voice_id))
    voice = result.scalar_one_or_none()
    if voice is None:
        raise HTTPException(status_code=404, detail="音色不存在")
    if data.name is not None:
        voice.name = data.name
    if data.description is not None:
        voice.description = data.description
    if data.ref_text is not None:
        voice.ref_text = data.ref_text
    await db.commit()
    await db.refresh(voice)
    return VoiceResponse(**voice.to_dict())


@router.delete("/api/voices/{voice_id}", tags=["voices"])
async def delete_voice(voice_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Voice).where(Voice.id == voice_id))
    voice = result.scalar_one_or_none()
    if voice is None:
        raise HTTPException(status_code=404, detail="音色不存在")
    # 删除关联音频文件
    if voice.file_path and os.path.isfile(voice.file_path):
        try:
            os.remove(voice.file_path)
        except Exception as e:
            logger.warning(f"Failed to delete voice file: {e}")
    await db.delete(voice)
    await db.commit()
    return {"code": 0, "msg": "ok"}


@router.get("/api/voices/{voice_id}/file", tags=["voices"])
async def get_voice_file(voice_id: int, db: AsyncSession = Depends(get_db)):
    """返回音色音频文件，供前端试听（浏览器 audio 直接引用）"""
    result = await db.execute(select(Voice).where(Voice.id == voice_id))
    voice = result.scalar_one_or_none()
    if voice is None:
        raise HTTPException(status_code=404, detail="音色不存在")
    if not voice.file_path:
        raise HTTPException(status_code=404, detail="该音色还没有音频文件")

    path = os.path.abspath(voice.file_path)
    upload_root = os.path.abspath(UPLOAD_DIR)
    if not path.startswith(upload_root + os.sep):
        raise HTTPException(status_code=403, detail="该音色的文件不在本机上传目录内")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="音频文件不存在")

    return FileResponse(path)


# ═══════════════════════════════════════════════════════════════════
#  Knowledge Base
# ═══════════════════════════════════════════════════════════════════

from app.config import load_settings
_settings = load_settings()


def _get_llm_service():
    """获取 LLM service（启动时已初始化，永远非空）"""
    from app.main import app
    return app.state.llm_service


@router.get("/api/knowledge/documents", response_model=list[KnowledgeResponse], tags=["knowledge"])
async def list_documents(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc()))
    docs = result.scalars().all()
    return [
        KnowledgeResponse(
            id=d.id, title=d.title,
            content_preview=d.content[:200] + "..." if len(d.content) > 200 else d.content,
            source_type=d.source_type, file_path=d.file_path,
            chunk_count=d.chunk_count,
            created_at=d.created_at.isoformat() if d.created_at else None,
        ) for d in docs
    ]


@router.post("/api/knowledge/documents", response_model=KnowledgeResponse, tags=["knowledge"])
async def create_document(data: KnowledgeCreate, db: AsyncSession = Depends(get_db)):
    doc = KnowledgeDocument(title=data.title, content=data.content, source_type=data.source_type)
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # 增量同步到向量库
    llm = _get_llm_service()
    if llm and llm._knowledge_base:
        n = await llm._knowledge_base.add_document(doc.id, doc.title, doc.content)
        doc.chunk_count = n
        await db.commit()

    return KnowledgeResponse(
        id=doc.id, title=doc.title,
        content_preview=doc.content[:200] + "..." if len(doc.content) > 200 else doc.content,
        source_type=doc.source_type, chunk_count=doc.chunk_count,
        created_at=doc.created_at.isoformat() if doc.created_at else None,
    )


@router.post("/api/knowledge/documents/upload", tags=["knowledge"])
async def upload_document(
    title: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    os.makedirs(_settings.knowledge_docs_path, exist_ok=True)
    ext = os.path.splitext(file.filename or "doc.txt")[1].lower()
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(_settings.knowledge_docs_path, filename)
    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)

    # 根据文件类型解析文本
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
            from io import BytesIO
            reader = PdfReader(BytesIO(content))
            text_content = "\n".join(
                page.extract_text() or "" for page in reader.pages
            )
        except Exception as e:
            logger.warning(f"PDF text extraction failed: {e}")
            text_content = f"[PDF 解析失败: {e}]"
    else:
        try:
            text_content = content.decode("utf-8")
        except UnicodeDecodeError:
            text_content = content.decode("latin-1", errors="replace")

    doc = KnowledgeDocument(title=title, content=text_content, source_type="file", file_path=filepath)
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # 增量同步到向量库
    llm = _get_llm_service()
    if llm and llm._knowledge_base:
        n = await llm._knowledge_base.add_document(doc.id, doc.title, doc.content)
        doc.chunk_count = n
        await db.commit()

    return {"code": 0, "id": doc.id, "file_path": filepath, "chunk_count": doc.chunk_count}


def _is_managed_doc_file(path: str) -> bool:
    """上传文件是否在知识库目录下（清空时只删自己管理的文件）"""
    try:
        root = os.path.abspath(_settings.knowledge_docs_path)
        return os.path.commonpath([root, os.path.abspath(path)]) == root
    except (ValueError, OSError):
        return False


@router.delete("/api/knowledge/documents", tags=["knowledge"])
async def clear_documents(db: AsyncSession = Depends(get_db)):
    """清空知识库：删除全部文档记录、上传的文件与向量索引"""
    result = await db.execute(select(KnowledgeDocument))
    docs = result.scalars().all()

    removed_files = 0
    for doc in docs:
        if doc.file_path and _is_managed_doc_file(doc.file_path) and os.path.exists(doc.file_path):
            try:
                os.remove(doc.file_path)
                removed_files += 1
            except OSError as e:
                logger.warning(f"删除知识库文件失败 {doc.file_path}: {e}")
        await db.delete(doc)
    await db.commit()

    llm = _get_llm_service()
    if llm and llm._knowledge_base:
        await llm._knowledge_base.clear()

    logger.info(f"Knowledge base cleared: {len(docs)} docs, {removed_files} files removed")
    return {"code": 0, "deleted": len(docs), "removed_files": removed_files}


@router.post("/api/knowledge/test", tags=["knowledge"])
async def test_knowledge_qa(data: KnowledgeQuery):
    """知识库问答测试：检索相关片段 + 用与直播相同的提示词生成回答（不写记忆）"""
    llm = _get_llm_service()
    kb = getattr(llm, "_knowledge_base", None) if llm else None

    if kb is None:
        return {
            "code": 0, "query": data.query, "answer": "", "chunks": [],
            "kb_ready": False, "llm_ready": bool(llm and llm.client),
            "message": "知识库未初始化，请检查 Embedding 配置后重启服务",
        }

    hits = await kb.search_with_scores(data.query, k=data.k)
    chunks = []
    for doc, distance in hits:
        meta = doc.metadata or {}
        chunks.append({
            "content": doc.page_content,
            "title": meta.get("title", ""),
            "doc_id": meta.get("doc_id", ""),
            "distance": round(float(distance), 4),
        })

    llm_ready = bool(llm and llm.client)
    message = ""
    if not chunks:
        message = "没有检索到相关片段：知识库为空，或问题与资料内容不相关"
    elif not llm_ready:
        message = "未配置 LLM API Key，只能看到检索结果，无法生成回答"

    answer = ""
    if chunks and llm_ready:
        kb_context = "\n".join(c["content"] for c in chunks)
        answer = await llm.answer_with_knowledge(data.query, kb_context)
        if not answer:
            message = "调用 LLM 失败，请检查模型配置或网络"

    return {
        "code": 0, "query": data.query, "answer": answer, "chunks": chunks,
        "kb_ready": kb.ready, "llm_ready": llm_ready, "message": message,
    }


@router.delete("/api/knowledge/documents/{doc_id}", tags=["knowledge"])
async def delete_document(doc_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(KnowledgeDocument).where(KnowledgeDocument.id == doc_id))
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.file_path and os.path.exists(doc.file_path):
        os.remove(doc.file_path)

    # 先从向量库删除
    llm = _get_llm_service()
    if llm and llm._knowledge_base:
        await llm._knowledge_base.delete_document(doc_id)

    await db.delete(doc)
    await db.commit()
    return {"code": 0, "msg": "ok"}


@router.post("/api/knowledge/rebuild", tags=["knowledge"])
async def rebuild_index():
    await _get_llm_service().rebuild_knowledge_base()
    return {"code": 0, "msg": "ok"}


# ═══════════════════════════════════════════════════════════════════
#  LiveTalking Sessions
# ═══════════════════════════════════════════════════════════════════

@router.get("/api/livetalking/sessions", tags=["livetalking"])
async def get_livetalking_sessions():
    """获取 LiveTalking 活跃 session 列表（供前端选择）"""
    from app.main import app
    sessions = await app.state.lt_client.fetch_sessions()
    return {"code": 0, "sessions": sessions}


# ═══════════════════════════════════════════════════════════════════
#  Livestream Control
# ═══════════════════════════════════════════════════════════════════

from app.services.play_queue import PlayQueue
from app.services.script_manager import ScriptManager
from app.services.danmaku.manager import MultiPlatformCollector
from app.services.danmaku.base import DanmakuMessage


async def _get_or_create_queue():
    """懒初始化播放队列（直播启动时）"""
    from app.main import app
    from app.database import async_session

    if app.state.play_queue is None:
        script_mgr = ScriptManager(async_session)
        queue = PlayQueue(script_manager=script_mgr, tts=getattr(app.state, 'tts_service', None))
        app.state.play_queue = queue
        app.state.script_manager = script_mgr

    return app.state.play_queue


@router.post("/api/livestream/start", tags=["livestream"])
async def start_livestream(req: LivestreamStartRequest):
    """启动直播：连接弹幕 + 连接数字人 + 启动队列"""
    from app.main import app
    from app.database import async_session
    from app.services.livetalking_client import DEFAULT_SESSION_ID, use_sse_for

    llm = app.state.llm_service
    lt_client = app.state.lt_client
    queue = await _get_or_create_queue()

    # 每次队列变更自动广播到前端（put_high/put_low/get_next 内部触发）
    queue.set_on_change(lambda: _broadcast_queue_update(queue))
    # 开播后先暂停：话术照常自动补位，但不出队；用户点「继续」再开始送 LiveTalking
    queue.pause()

    # 1. 重新加载最新人设（前端可能刚改了 persona）
    async with async_session() as db:
        persona = await _get_or_create_persona(db)
        llm.persona = persona.to_dict()

    # 2. 连接数字人服务
    #    会话的多角色列表一律以 offer 参数为准（前端在开播请求里带上同一份
    #    multiavatar_config），后端不再向引擎查询会话配置。
    #    webrtc   — session 由前端 offer 创建，播放结束走前端 datachannel → /ws
    #    其他     — LiveTalking 启动时已建好 session（virtualcam/rtmp 固定为 '0'），
    #               播放结束走后端 SSE；此时前端没有 offer，回退到引擎会话配置
    is_cloud = getattr(lt_client, "is_cloud", False)
    if is_cloud and not req.session_id:
        raise HTTPException(status_code=400, detail="云服务需要浏览器先建立 WebRTC 会话（session_id 为空）")

    session_id = req.session_id or DEFAULT_SESSION_ID
    lt_client.set_session(session_id)
    lt_client.set_multiavatar(req.multiavatar)
    # 本地非 webrtc 时前端没有 offer，退回到引擎会话里的多角色配置
    if not req.multiavatar and not is_cloud and use_sse_for(lt_client.transport):
        await lt_client.fetch_multiavatar()
    await lt_client.connect()

    # ── 播放调度 ──
    _playback_lock = asyncio.Lock()       # 防止重复出队

    async def do_send(item):
        """发送一条到 LiveTalking"""
        if item.type == "video" and item.content:
            await lt_client.load_media(item.content)
        elif item.type == "audio" and item.content:
            await lt_client.send_audio(item.content, item.metadata.get("avatarid"))
        else:
            await lt_client.send_text(item.content, item.metadata.get("avatarid"))
        await _broadcast_status({
            "type": "playback_started",
            "item_id": item.id,
            "source": item.source,
            "title": item.metadata.get("title", ""),
            "content_preview": item.preview[:80],
        })

    async def try_play_next():
        """出队并发送（带锁，同一时刻只执行一次）"""
        if _playback_lock.locked():
            return
        async with _playback_lock:
            while True:
                # 直播已停止：结束这个等待出队的任务，避免空转
                if not getattr(app.state, "_livestream_running", False):
                    logger.info("Livestream stopped, playback loop exits")
                    return

                # 暂停期间不出队（开播后默认也是暂停态）：等「继续」再触发
                if queue.paused:
                    logger.info("Playback paused, waiting for resume")
                    return

                # 阻塞等待队列有数据
                item = await queue.get_next()
                if item is None:
                    await asyncio.sleep(0.3)
                    continue

                try:
                    await do_send(item)
                except Exception as exc:
                    # 发送失败绝不能让这个 task 异常退出：没有开口就不会有
                    # status:end / playback_ended，也就再没有东西触发下一条，
                    # 整个直播会永久卡在队列上。丢掉这条，继续下一条。
                    logger.exception(f"发送失败，跳过队列项 {item.id}: {exc}")
                    await _broadcast_status({
                        "type": "playback_failed",
                        "item_id": item.id,
                        "title": item.metadata.get("title", ""),
                        "message": str(exc),
                    })
                    # LiveTalking 不通时给个间隔，避免瞬间把队列刷空
                    await asyncio.sleep(0.5)
                    continue

                return

    # 播放结束触发下一条：
    #   webrtc — 前端 datachannel 收到 status:end 后经 /ws 通知 → app.state._try_play_next
    #   其他   — 后端 SSE 收到 status:end 直接回调
    app.state._try_play_next = try_play_next
    if use_sse_for(lt_client.transport):
        async def on_sse_playback_ended():
            # 前端不连视频，用 WS 事件驱动「说话中」状态显示
            await _broadcast_status({"type": "playback_ended"})
            await try_play_next()

        lt_client.on_playback_ended(on_sse_playback_ended)
        logger.info(f"Playback driven by backend SSE (transport={lt_client.transport})")
    else:
        logger.info("Playback driven by frontend datachannel")

    # 3. 连接弹幕平台
    app.state.collector = MultiPlatformCollector()

    async def on_danmaku(msg: DanmakuMessage):
        await _broadcast_event(msg)
        app.state._danmaku_count = getattr(app.state, '_danmaku_count', 0) + 1

        llm = app.state.llm_service
        if msg.msg_type == "danmaku" and llm:
            reply, avatarid = await llm.generate_reply(
                msg.content, msg.sender, avatars=lt_client.multiavatar
            )
            if reply:
                # 回复先上弹幕流，让观众看到「提问 → 回答」的完整一来一回
                await _broadcast({
                    "type": "reply",
                    "platform": msg.platform,
                    "sender": llm.persona.get("name") or "数字人",
                    "content": reply,
                    "reply_to": msg.sender,
                    "timestamp": datetime.now().timestamp(),
                })
                from app.services.play_queue import QueueItem
                await queue.put_high(QueueItem(
                    type="text", content=reply, source="danmaku",
                    metadata={
                        "sender": msg.sender,
                        "original": msg.content,
                        "avatarid": avatarid,
                        # 队列里显示的标题：说明这条回复是在回答谁
                        "title": f"{msg.sender}：{msg.content}",
                    },
                ))
        elif msg.msg_type == "gift":
            from app.services.play_queue import QueueItem
            await queue.put_high(QueueItem(
                type="text", content=f"谢谢{msg.sender}的{msg.content}！", source="gift",
                metadata={"sender": msg.sender, "title": f"{msg.sender} 送出 {msg.content}"},
            ))
        elif msg.msg_type == "follow":
            from app.services.play_queue import QueueItem
            await queue.put_high(QueueItem(
                type="text", content=f"欢迎{msg.sender}关注直播间！", source="follow",
                metadata={"sender": msg.sender, "title": f"{msg.sender} 关注了直播间"},
            ))

    app.state.collector.on_message(on_danmaku)
    # 保存 handler 引用供 mock 接口使用
    app.state._danmaku_handler = on_danmaku
    await app.state.collector.connect(req.platform, req.room_id)

    # 4. 启动队列自动补位
    await queue.start_auto_fill(min_size=_settings.queue_min_size, interval=_settings.queue_auto_fill_interval)

    # 5. 记录直播状态
    app.state._livestream_running = True
    app.state._room_id = req.room_id
    app.state._session_id = session_id
    app.state._danmaku_count = 0

    # 6. 不自动出队：等用户点「继续」才开始播放
    await _broadcast_status({"type": "status_change", "running": True, "room_id": req.room_id})
    await _broadcast_status({"type": "queue_paused", "paused": True})
    logger.info(f"Livestream started: room={req.room_id}, session={session_id}, transport={lt_client.transport}")
    return {"code": 0, "msg": "ok"}


@router.get("/api/queue", tags=["queue"])
async def get_queue():
    """获取当前播放队列快照（HTTP 轮询降级方案）"""
    from app.main import app
    queue = app.state.play_queue
    if queue is None:
        return {"high": [], "low": []}
    return await queue.snapshot()


@router.post("/api/queue/pause", tags=["queue"])
async def pause_queue():
    """暂停队列：当前这条播完后不再播放下一话术"""
    from app.main import app
    queue = app.state.play_queue
    if queue is None or not getattr(app.state, "_livestream_running", False):
        raise HTTPException(status_code=400, detail="直播未启动")
    queue.pause()
    await _broadcast_status({"type": "queue_paused", "paused": True})
    logger.info("Queue paused by user")
    return {"code": 0, "msg": "ok", "paused": True}


@router.post("/api/queue/resume", tags=["queue"])
async def resume_queue():
    """继续队列：立即接着播下一条（开播后默认暂停，首次调用即开始播放）"""
    from app.main import app
    queue = app.state.play_queue
    if queue is None or not getattr(app.state, "_livestream_running", False):
        raise HTTPException(status_code=400, detail="直播未启动")
    queue.resume()
    await _broadcast_status({"type": "queue_paused", "paused": False})
    # 暂停时播完的那条已经丢了触发，这里补一次
    handler = getattr(app.state, "_try_play_next", None)
    if handler:
        asyncio.create_task(handler()).add_done_callback(_log_task_exception)
    logger.info("Queue resumed by user")
    return {"code": 0, "msg": "ok", "paused": False}


@router.post("/api/livestream/stop", tags=["livestream"])
async def stop_livestream():
    """停止直播"""
    from app.main import app

    # 停止弹幕
    if app.state.collector:
        try:
            await app.state.collector.disconnect()
        except Exception as e:
            logger.warning(f"Disconnect collector error: {e}")
        app.state.collector = None

    # 停止队列（清掉残留的暂停状态，下一场开播时会重新暂停等待）
    if app.state.play_queue:
        await app.state.play_queue.stop_auto_fill()
        await app.state.play_queue.clear()
        app.state.play_queue.resume()

    # 断开 LiveTalking（保留 session）
    if app.state.lt_client:
        await app.state.lt_client.disconnect()

    app.state._try_play_next = None
    app.state._livestream_running = False
    await _broadcast_status({"type": "status_change", "running": False})
    logger.info("Livestream stopped")
    return {"code": 0, "msg": "ok"}


@router.post("/api/mock/danmaku", tags=["mock"])
async def mock_danmaku(
    content: str = Form(default="主播好厉害！"),
    sender: str = Form(default="测试观众"),
    msg_type: str = Form(default="danmaku"),
):
    """模拟弹幕/礼物/关注事件（仅测试用）"""
    from app.main import app
    handler = getattr(app.state, '_danmaku_handler', None)
    if handler is None:
        raise HTTPException(status_code=400, detail="直播未启动，无法模拟弹幕")

    from app.services.danmaku.base import DanmakuMessage
    msg = DanmakuMessage(
        platform="mock",
        sender=sender,
        content=content,
        msg_type=msg_type,
    )
    await handler(msg)
    logger.info(f"Mock danmaku: [{msg_type}] {sender}: {content}")
    return {"code": 0, "msg": "ok"}


@router.get("/api/livestream/status", response_model=LivestreamStatusResponse, tags=["livestream"])
async def get_livestream_status():
    """获取直播状态"""
    from app.main import app
    queue = app.state.play_queue
    running = getattr(app.state, '_livestream_running', False)
    return LivestreamStatusResponse(
        running=running,
        room_id=getattr(app.state, '_room_id', ''),
        session_id=getattr(app.state, '_session_id', ''),
        queue_high_count=queue.high_length if queue else 0,
        queue_low_count=queue.low_length if queue else 0,
        queue_paused=queue.paused if queue else False,
        danmaku_count=getattr(app.state, '_danmaku_count', 0),
        is_speaking=False,
    )


@router.post("/api/livestream/interrupt", tags=["livestream"])
async def interrupt_livestream():
    """打断当前播放"""
    from app.main import app
    if app.state.lt_client:
        try:
            await app.state.lt_client.interrupt()
        except Exception as exc:
            logger.warning(f"打断失败: {exc}")
            raise HTTPException(status_code=502, detail=f"打断失败：{exc}")
    return {"code": 0, "msg": "ok"}


# ═══════════════════════════════════════════════════════════════════
#  WebSocket（前端实时事件推送）
# ═══════════════════════════════════════════════════════════════════

_ws_clients: set[WebSocket] = set()


async def _broadcast_event(msg: DanmakuMessage):
    """广播弹幕事件给所有前端 WebSocket 客户端"""
    data = {
        "type": msg.msg_type,
        "platform": msg.platform,
        "sender": msg.sender,
        "content": msg.content,
        "timestamp": msg.timestamp,
    }
    await _broadcast(data)


async def _broadcast_queue_update(queue: PlayQueue):
    """广播队列更新"""
    snapshot = await queue.snapshot()
    await _broadcast({"type": "queue_update", "data": snapshot})


async def _broadcast_status(data: dict):
    """广播状态变更"""
    await _broadcast(data)


def _log_task_exception(task: asyncio.Task):
    """兜底记录后台任务异常。

    不挂这个回调的话，任务内未捕获的异常只会变成一句
    "Task exception was never retrieved"，且要等 GC 时才打出来，很容易漏掉。
    """
    if task.cancelled():
        return
    exc = task.exception()
    if exc:
        logger.error(f"后台任务异常退出: {exc}", exc_info=exc)


async def _broadcast(data: dict):
    """向所有已连接的 WebSocket 客户端发送消息"""
    dead: set[WebSocket] = set()
    for ws in _ws_clients:
        try:
            await ws.send_json(data)
        except Exception:
            dead.add(ws)
    _ws_clients.difference_update(dead)


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """前端 WebSocket 连接（双向：下行广播事件，上行播放控制）"""
    await ws.accept()
    _ws_clients.add(ws)
    logger.info(f"Frontend WS connected (total={len(_ws_clients)})")
    try:
        while True:
            raw = await ws.receive_text()
            # 上行消息：前端 datachannel 收到 status:end 后通知后端播下一条
            try:
                data = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                continue
            if data.get("type") == "playback_ended":
                from app.main import app
                handler = getattr(app.state, "_try_play_next", None)
                if handler:
                    logger.info("Playback ended (from frontend datachannel)")
                    asyncio.create_task(handler()).add_done_callback(_log_task_exception)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning(f"WS error: {e}")
    finally:
        _ws_clients.discard(ws)
        logger.info(f"Frontend WS disconnected (total={len(_ws_clients)})")
