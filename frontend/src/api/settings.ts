import client from './client'

export interface AppSettingsData {
  livetalking_base_url: string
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
  tts_model: string
  tts_voice: string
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

/** 测试 Embedding 连通性（用表单当前值，未保存的编辑也会生效） */
export async function testEmbedding(
  payload: Pick<AppSettingsData, 'embedding_api_key' | 'embedding_base_url' | 'embedding_model'>
): Promise<ServiceTestResult> {
  const { data } = await client.post('/api/settings/test-embedding', payload)
  return data.data
}
