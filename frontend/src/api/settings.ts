import client from './client'

export interface AppSettingsData {
  /** 数字人服务模式：local 直连本地 LiveTalking；cloud 直连云服务 */
  livetalking_mode: 'local' | 'cloud'
  livetalking_base_url: string
  /** 云服务 API 根地址（到 /api 为止）与访问 Token */
  cloud_base_url: string
  cloud_token: string
  /** LiveTalking 输出方式：webrtc 前端直连；其他（virtualcam/rtmp/rtcpush/livekit）后端 SSE 驱动 */
  livetalking_transport: string
  llm_api_key: string
  llm_base_url: string
  llm_model: string
  embedding_api_key: string
  embedding_base_url: string
  embedding_model: string
  tts_enabled: boolean
  tts_base_url: string
  /** TTS Model：无默认值，由「获取」按钮从服务端 /v1/models 拉取后填入 */
  tts_model: string
  /** 直播使用的音色（voice 表 id）；null 表示用服务端默认音色 */
  tts_voice_id: number | null
  /** 话术补位播放方式：sequential 按列表顺序，random 加权随机 */
  script_play_mode: 'sequential' | 'random'
}

export async function getSettings(): Promise<AppSettingsData> {
  const { data } = await client.get('/api/settings')
  return data.data
}

export async function updateSettings(payload: Partial<AppSettingsData>): Promise<AppSettingsData> {
  const { data } = await client.put('/api/settings', payload)
  return data.data
}

export async function reloadSettings(): Promise<void> {
  await client.post('/api/settings/reload')
}

/** 服务连通性测试结果 */
export interface ServiceTestResult {
  ok: boolean
  message: string
  latency_ms?: number
  model?: string
}

/** 测试 LLM 连通性（用表单当前值，未保存的编辑也会生效） */
export async function testLLM(
  payload: Pick<AppSettingsData, 'llm_api_key' | 'llm_base_url' | 'llm_model'>
): Promise<ServiceTestResult> {
  const { data } = await client.post('/api/settings/test-llm', payload)
  return data.data
}

/** 「获取模型」结果：供应商 /models 返回的模型 id 列表 */
export interface ProviderModelsResult {
  ok: boolean
  models: string[]
  count?: number
  message: string
}

/** 从 LLM 供应商的 /models 拉取模型列表（用表单当前 Key / Base URL） */
export async function listLlmModels(payload: {
  llm_api_key: string
  llm_base_url: string
}): Promise<ProviderModelsResult> {
  const { data } = await client.post('/api/settings/list-llm-models', payload)
  return data.data
}

/** 从 Embedding 供应商的 /models 拉取模型列表（用表单当前 Key / Base URL） */
export async function listEmbeddingModels(payload: {
  embedding_api_key: string
  embedding_base_url: string
}): Promise<ProviderModelsResult> {
  const { data } = await client.post('/api/settings/list-embedding-models', payload)
  return data.data
}

/** 测试 Embedding 连通性（用表单当前值，未保存的编辑也会生效） */
export async function testEmbedding(
  payload: Pick<AppSettingsData, 'embedding_api_key' | 'embedding_base_url' | 'embedding_model'>
): Promise<ServiceTestResult> {
  const { data } = await client.post('/api/settings/test-embedding', payload)
  return data.data
}

/** 「获取」的结果：从 /v1/models 取到的第一个 model id */
export interface TtsModelsResult extends ServiceTestResult {
  count?: number
}

/** 从 TTS 服务的 /v1/models 获取第一个 model id（用表单当前地址，无需先保存） */
export async function listTtsModels(
  payload: Pick<AppSettingsData, 'tts_base_url'>
): Promise<TtsModelsResult> {
  const { data } = await client.post('/api/settings/list-tts-models', payload)
  return data.data
}

/**
 * 测试语音合成：用上传的参考音频（wav）请求一次 /v1/audio/speech 做音色克隆。
 * 后端会把它转成 base64 的 voice_ref 发给 audio.cpp。
 */
export async function testTts(payload: {
  tts_base_url: string
  tts_model: string
  /** 参考音频对应的文字，可选，能提升克隆效果 */
  reference_text?: string
  file: File
}): Promise<ServiceTestResult> {
  const form = new FormData()
  form.append('tts_base_url', payload.tts_base_url)
  form.append('tts_model', payload.tts_model)
  form.append('reference_text', payload.reference_text || '')
  form.append('file', payload.file)
  const { data } = await client.post('/api/settings/test-tts', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    // 音色克隆首次合成可能较慢，且参考音频有上传时间
    timeout: 60000,
  })
  return data.data
}

/** 设置直播使用的音色；传 null 表示用服务端默认音色 */
export async function setTtsVoice(voiceId: number | null): Promise<void> {
  await client.put('/api/settings/tts-voice', { voice_id: voiceId })
}
