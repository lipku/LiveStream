###############################################################################
#  LLM Service — 记忆管理 + 知识库 RAG + 弹幕回复生成
###############################################################################

import os
import re
from typing import AsyncIterator

from openai import AsyncOpenAI
from app.config import load_settings
from app.utils.logger import logger

# 标点符号列表 — 用于流式分句
_PUNCTUATION = ",.!;:，。！？：；"

_cfg = load_settings()


class LLMService:
    """LLM 服务：人设驱动 + 短期记忆 + 知识库增强"""

    def __init__(self, persona: dict, llm_api_key: str = "", llm_base_url: str = "",
                 llm_model: str = "", embedding_api_key: str = "",
                 embedding_base_url: str = "", embedding_model: str = ""):
        self.persona = persona
        self.llm_api_key = llm_api_key or os.getenv("OPENAI_API_KEY", "")
        self.llm_base_url = llm_base_url
        self.llm_model = llm_model
        self.embedding_api_key = embedding_api_key or os.getenv("EMBEDDING_API_KEY", "")
        self.embedding_base_url = embedding_base_url
        self.embedding_model = embedding_model

        if self.llm_api_key:
            self.client = AsyncOpenAI(
                api_key=self.llm_api_key,
                base_url=self.llm_base_url,
            )
        else:
            self.client = None
            logger.warning("LLM API key not configured — danmaku replies will be empty")

        # 短期记忆
        self._memory: dict[str, list[dict]] = {}
        self._memory_window = _cfg.memory_window_size
        # 知识库（延迟初始化）
        self._knowledge_base = None

    # ── 记忆管理 ──────────────────────────────────────────────────

    def _get_memory(self, user_id: str) -> list[dict]:
        """获取指定用户的对话历史"""
        if user_id not in self._memory:
            self._memory[user_id] = []
        return self._memory[user_id]

    def add_to_memory(self, user_id: str, role: str, content: str):
        """添加一条对话到记忆"""
        mem = self._get_memory(user_id)
        mem.append({"role": role, "content": content})
        # 保持窗口大小
        while len(mem) > self._memory_window * 2:  # user+assistant pairs
            mem.pop(0)

    def _build_messages(
        self, message: str, sender: str, kb_context: str = ""
    ) -> list[dict]:
        """构建发给 LLM 的完整消息列表"""
        system_prompt = self._build_system_prompt(kb_context)
        messages = [{"role": "system", "content": system_prompt}]
        # 添加该用户的对话历史
        messages.extend(self._get_memory(sender))
        # 添加当前消息（标注发送者）
        messages.append({"role": "user", "content": f"[{sender}] {message}"})
        return messages

    def _build_system_prompt(self, kb_context: str = "") -> str:
        """根据人设构建 system prompt"""
        p = self.persona
        parts = [
            f"你是{p.get('name', '小助手')}，一位正在直播的主播。",
            f"性格特点：{p.get('personality', '热情友好')}",
            f"说话风格：{p.get('style', '轻松活泼')}",
            f"知识范围：{p.get('knowledge_scope', '日常闲聊')}",
        ]
        forbidden = p.get("forbidden_topics", [])
        if forbidden:
            parts.append(f"禁止谈论以下话题：{'、'.join(forbidden)}")

        parts.extend([
            "",
            "直播间有观众发弹幕时，你需要：",
            "1. 如果弹幕是提问，严格按照知识库内容，不要随意发挥，用口语化的方式简短回答",
            "2. 如果弹幕是闲聊，用风趣幽默的方式互动",
            "3. 回复控制在1-2句话，适合TTS语音播报",
            "4. 不要使用表情符号和特殊字符",
            "5. 直接输出回复内容，不要加任何前缀或修饰",
        ])

        if kb_context:
            parts.append(f"\n参考知识：\n{kb_context}")

        return "\n".join(parts)

    # ── 弹幕回复生成 ──────────────────────────────────────────────

    async def generate_reply(
        self, message: str, sender: str, avatars: list[dict] | None = None
    ) -> tuple[str, str]:
        """为弹幕生成回复，返回 (reply, avatarid)。

        当传入多个角色时，LLM 自动选择最合适的角色并返回 avatarid，
        否则 avatarid 为空（由发送端随机兜底）。
        """
        if self.client is None:
            return "", ""

        # 检索知识库
        kb_context = ""
        if self._knowledge_base:
            try:
                docs = await self._knowledge_base.search(message, k=2)
                if docs:
                    kb_context = "\n".join(d.page_content for d in docs)
            except Exception as e:
                logger.warning(f"Knowledge base search failed: {e}")

        messages = self._build_messages(message, sender, kb_context)
        logger.info(f"LLM messages: {messages}")

        # 多角色路由：注入角色列表，要求 LLM 首行输出 AVATAR:<id>
        avatar_list = self._avatar_list(avatars)
        if avatar_list:
            messages[0]["content"] += "\n\n" + self._avatar_router_prompt(avatar_list)

        try:
            response = await self.client.chat.completions.create(
                model=self.llm_model,
                messages=messages,
                max_tokens=200,
                temperature=0.8,
            )
            reply = response.choices[0].message.content or ""
            reply = reply.strip()

            # 解析 AVATAR 标记
            avatarid = ""
            if avatar_list:
                reply, avatarid = self._parse_avatar_reply(reply, avatar_list)

            # 记录到记忆（去掉 AVATAR 标记后的正文）
            self.add_to_memory(sender, "user", message)
            self.add_to_memory(sender, "assistant", reply)

            return reply, avatarid
        except Exception as e:
            logger.error(f"LLM generate failed: {e}")
            return "", ""

    @staticmethod
    def _avatar_list(avatars: list[dict] | None) -> list[dict]:
        """规范化角色列表，返回 [{avatarid, desc}]"""
        if not avatars:
            return []
        result = []
        for a in avatars:
            if not isinstance(a, dict):
                continue
            avatarid = a.get("avatarid") or a.get("avatar_id")
            if avatarid:
                result.append({"avatarid": avatarid, "desc": a.get("desc", "")})
        return result

    @staticmethod
    def _avatar_router_prompt(avatar_list: list[dict]) -> str:
        """构建多角色路由指令，要求 LLM 首行输出 AVATAR:<id>"""
        lines = [
            "直播间当前有多个数字人形象，请根据弹幕内容选择最合适的一个回答：",
        ]
        for a in avatar_list:
            lines.append(f"- {a['avatarid']}: {a['desc']}")
        lines.extend([
            "输出格式（严格遵守）：",
            "第一行：AVATAR:<角色id>",
            "后续每行：该角色的口语化回复内容",
            "第一行只能输出 AVATAR:<id>，不能有其他内容。",
        ])
        return "\n".join(lines)

    @staticmethod
    def _parse_avatar_reply(reply: str, avatar_list: list[dict]) -> tuple[str, str]:
        """解析 LLM 首行 AVATAR:<id> 标记，返回 (正文, avatarid)"""
        valid = {a["avatarid"] for a in avatar_list}
        first_line = reply.split("\n", 1)[0].strip()
        m = re.match(r"^AVATAR:(\S+)", first_line)
        if m and m.group(1) in valid:
            avatarid = m.group(1)
            body = reply.split("\n", 1)[1].strip() if "\n" in reply else ""
            return body, avatarid
        # 未识别标记：保留原文，不指定角色（由发送端兜底）
        return reply, ""

    async def generate_reply_stream(self, message: str, sender: str) -> AsyncIterator[str]:
        """流式生成弹幕回复，按标点分句 yield"""
        if self.client is None:
            yield ""
            return

        kb_context = ""
        if self._knowledge_base:
            try:
                docs = await self._knowledge_base.search(message, k=2)
                if docs:
                    kb_context = "\n".join(d.page_content for d in docs)
            except Exception:
                pass

        messages = self._build_messages(message, sender, kb_context)

        try:
            stream = await self.client.chat.completions.create(
                model=self.llm_model,
                messages=messages,
                max_tokens=200,
                temperature=0.8,
                stream=True,
            )

            buffer = ""
            full_reply = ""
            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta is None:
                    continue

                for ch in delta:
                    buffer += ch
                    if ch in _PUNCTUATION and len(buffer) > 5:
                        sentence = buffer.strip()
                        if sentence:
                            yield sentence
                            full_reply += sentence
                        buffer = ""

            # 剩余内容
            if buffer.strip():
                yield buffer.strip()
                full_reply += buffer.strip()

            # 记录到记忆
            if full_reply:
                self.add_to_memory(sender, "user", message)
                self.add_to_memory(sender, "assistant", full_reply)

        except Exception as e:
            logger.error(f"LLM streaming failed: {e}")
            yield ""

    # ── 知识库 ────────────────────────────────────────────────────

    async def init_knowledge_base(self):
        """初始化知识库（从数据库加载文档并构建向量索引）"""
        try:
            from app.services.knowledge_base import KnowledgeBase
            self._knowledge_base = KnowledgeBase(
                docs_path=_cfg.knowledge_docs_path,
                persist_path=_cfg.chroma_persist_path,
                embedding_model=self.embedding_model,
                api_key=self.embedding_api_key,
                base_url=self.embedding_base_url,
            )
            await self._knowledge_base.initialize()
            logger.info("Knowledge base initialized")
        except Exception as e:
            logger.warning(f"Knowledge base init failed (will operate without KB): {e}")
            self._knowledge_base = None

    async def rebuild_knowledge_base(self):
        """重建知识库索引"""
        if self._knowledge_base:
            await self._knowledge_base.rebuild()
            logger.info("Knowledge base rebuilt")

    async def answer_with_knowledge(self, question: str, kb_context: str = "") -> str:
        """知识库问答测试：用给定参考知识直接回答。

        与弹幕回复共用同一套 system prompt（人设 + 口语化、1-2 句），
        但不读写短期记忆，避免污染真实观众的对话上下文。
        """
        if self.client is None:
            return ""

        messages = [
            {"role": "system", "content": self._build_system_prompt(kb_context)},
            {"role": "user", "content": f"[测试观众] {question}"},
        ]
        try:
            response = await self.client.chat.completions.create(
                model=self.llm_model,
                messages=messages,
                max_tokens=300,
                temperature=0.3,  # 测试看重准确性，比直播时更保守
            )
            return (response.choices[0].message.content or "").strip()
        except Exception as e:
            logger.error(f"Knowledge QA test failed: {e}")
            return ""

    # ── 话术泛化 ──────────────────────────────────────────────────

    _GENERALIZE_PROMPT = """你是直播话术改写助手。把用户给出的直播话术改写成「变量模板」，让每场直播的说法都不一样。

模板语法（两种，可混用）：
1. {句子A/句子B/句子C} —— 表示整句（或整段）的多个说法，直播时随机选一个。用半角 / 分隔。
2. [词1|词2|词3] —— 表示同一个词的多个同义表达，直播时随机选一个。用半角 | 分隔。

要求：
- 至少为每一个自然句提供一个 {句子A/句子B/句子C} 整句候选组，每个组给 2~3 个说法。
- 句中关键的名词、动词、形容词尽量用 [词1|词2|词3] 做同义变量，每个组给 2~4 个词。
- 所有候选的意思必须与原文一致，不能改变商品信息、价格、数字、优惠等事实。
- 保留原文语气（热情、口语化），句子完整，适合语音播报。
- 不要使用表情符号、引号、序号、解释或任何额外文字。
- 只输出改写后的模板正文，不要输出「模板：」之类的前缀。

示例输入：
家人们，今天这款产品真的很划算，赶紧下单吧！

示例输出：
{家人们/各位朋友/兄弟姐妹们}，{今天/现在/眼下}这款[产品/宝贝/商品]真的[很划算/超值/性价比超高]，[赶紧/马上/抓紧][下单/购买/拍下]吧！"""

    async def generalize_script(self, text: str) -> str:
        """把话术改写成变量模板，供播放时随机选词。

        返回空串表示未配置 LLM 或调用失败，由调用方决定如何提示。
        不读写短期记忆，避免污染真实观众的对话上下文。
        """
        if self.client is None or not text.strip():
            return ""

        try:
            response = await self.client.chat.completions.create(
                model=self.llm_model,
                messages=[
                    {"role": "system", "content": self._GENERALIZE_PROMPT},
                    {"role": "user", "content": text},
                ],
                max_tokens=min(2000, max(400, len(text) * 4)),
                temperature=0.5,
            )
            template = (response.choices[0].message.content or "").strip()
            # 去掉模型偶尔包上的代码块围栏
            if template.startswith("```"):
                template = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", template).strip()
            return template
        except Exception as e:
            logger.error(f"Script generalization failed: {e}")
            return ""
