// ── Persona ──
export interface PersonaConfig {
  id: number
  name: string
  personality: string
  style: string
  knowledge_scope: string
  forbidden_topics: string[]
  updated_at: string | null
}

// ── Script ──
export interface Script {
  id: number
  title: string
  type: 'text' | 'audio' | 'video'
  content: string
  /** AI 泛化模板：{} 内 / 分割整句、[] 内 | 分割同义词；空串表示未泛化 */
  generalized: string
  file_path: string | null
  tags: string[]
  enabled: boolean
  /** 播放顺序：顺序模式下按此升序轮转 */
  sort_order: number
  play_count: number
  last_used_at: string | null
  created_at: string | null
  updated_at: string | null
}

// ── Voice（音色样本）──
export interface Voice {
  id: number
  name: string
  description: string
  /** 参考文本：音频样本对应的文字内容 */
  ref_text: string
  file_path: string | null
  created_at: string | null
  updated_at: string | null
}

// ── Knowledge ──
export interface KnowledgeDoc {
  id: number
  title: string
  content_preview: string
  source_type: 'text' | 'file'
  file_path: string | null
  chunk_count: number
  created_at: string | null
}

/** 知识库问答测试命中片段：distance 越小越相关 */
export interface KnowledgeQAChunk {
  content: string
  title: string
  doc_id: string
  distance: number
}

export interface KnowledgeQAResult {
  query: string
  /** 数字人的回答（LLM 未配置或调用失败时为空） */
  answer: string
  chunks: KnowledgeQAChunk[]
  kb_ready: boolean
  llm_ready: boolean
  /** 后端给出的提示：索引为空 / 未配置 Key / 调用失败等 */
  message: string
}

// ── Danmaku ──
export interface DanmakuEvent {
  type: string
  platform: string
  sender: string
  content: string
  timestamp: number
  /** 仅 type === 'reply'：这条回答的是哪位观众 */
  reply_to?: string
}

// ── Queue ──
export interface QueueItem {
  id: string
  type: string
  source: string
  /** 来源标题：话术标题 / 「观众A：弹幕内容」等，可能为空 */
  title: string
  content_preview: string
  level: 'high' | 'low'
}

/** 正在播放的队列项（playback_started 广播） */
export interface PlayingItem {
  id: string
  source: string
  title: string
  content_preview: string
}

export interface QueueSnapshot {
  high: QueueItem[]
  low: QueueItem[]
}

// ── Livestream ──
export interface LivestreamStatus {
  running: boolean
  room_id: string
  session_id: string
  queue_high_count: number
  queue_low_count: number
  /** 队列是否已暂停（开播后默认暂停；暂停后播完当前这条就不再出队） */
  queue_paused: boolean
  danmaku_count: number
  is_speaking: boolean
}

export interface LivetalkingSession {
  sessionid: string
  model: string
  speaking: boolean
  avatar_id: string
  transport: string
}

// ── WS Message ──
export interface WSMessage {
  type: string
  [key: string]: any
}

// ── Avatar（形象管理，本地来自 /api/avatar，云端来自 /avatar/list）──
export interface AdminAvatar {
  avatar_id: string
  name: string
  description: string
  model_type: string
  /** pending / running / completed / failed / '' */
  status: string
  thumbnail: string
  created_at: string
  updated_at: string
  /** 云服务：形象记录主键，更新/删除需要（本地按 avatar_id 操作） */
  id?: number
  /** 云服务：生成任务 id，用于刷新页面后恢复轮询 */
  task_id?: string
  /** 云服务：是否公开 */
  is_public?: boolean
}

/** LiveTalking 生成任务状态 */
export interface AvatarTask {
  task_id: string
  model_type: string
  avatar_id: string
  status: string
  progress: number
  error_msg: string
}

// ── 动作编排（本地 /api/multiavatar，云端 /customAction）──
/** 实时切换形象列表项；云端序列化还会带上 id / imgcache_num 等字段，透传即可 */
export interface MultiavatarItem {
  avatarid: string
  desc?: string
  id?: number
  imgcache_num?: number
}

export interface MultiavatarAction {
  id: number
  name: string
  avatar_id: string
  multiavatar_config: MultiavatarItem[]
  description: string
  created_at: string
  updated_at: string
  /** 云服务：动作素材配置（本应用不改动，编辑时原样回传避免清空） */
  custom_config?: any[]
}

/** 发起 WebRTC offer 时可附带的会话参数 */
export interface OfferParams {
  avatar?: string
  model?: string
  multiavatar_config?: string
  /**
   * 实时输入源，覆盖服务端启动参数 --liveavatar：
   * 'rtcrecv' = 浏览器本地摄像头推流；数字 = 服务端摄像头序号；不传 = 用预置视频帧
   */
  liveavatar?: string | number
  /** 云服务：TTS 处理器类型（豆包为 doubao） */
  tts?: string
  /** 云服务：参考音色（豆包音色 ID） */
  refaudio?: string
}

/**
 * 本地摄像头采集参数。
 *
 * 只在浏览器侧生效（getUserMedia 约束），不随 offer 下发给服务端 —— 服务端的
 * --liveavatar_width/height/fps 只作用于服务端自己采集的摄像头。
 * 任一维度为 0 表示不限制，交给摄像头默认档位。
 */
export interface LocalCameraCapture {
  width: number
  height: number
  fps: number
}
