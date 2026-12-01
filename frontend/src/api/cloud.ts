/**
 * 云服务（gin-vue-admin）接口客户端
 *
 * 浏览器直连云服务：所有请求带 x-token，响应为 {code, data, msg}（0 成功）。
 * 返回的数据统一归一化成与本地 LiveTalking 相同的类型，视图层无需区分模式。
 *
 * 注意：云服务需在服务端开启 CORS（允许本站 Origin 与 x-token 头）。
 */

import type { AdminAvatar, AvatarTask, MultiavatarAction, MultiavatarItem } from '@/types'

export interface CloudConfig {
  baseUrl: string
  token: string
}

/** 去掉结尾斜杠；地址为空时由调用方先行校验 */
function trimBase(url: string): string {
  return (url || '').replace(/\/+$/, '')
}

/**
 * 云服务返回的资源地址可能是两种形态：
 *   - OSS 绝对地址（UCloud 等带签名，直接用）
 *   - 相对路径（服务端用本地存储时，如 uploads/file/avatars/xx/thumbnail.jpg）
 * 后者必须拼上云服务地址（含 /api 前缀，与云平台前端一致），
 * 否则浏览器会把它当成后端地址下的路径而 404。
 */
export function resolveCloudAssetUrl(baseUrl: string, path: string): string {
  if (!path) return ''
  if (/^(https?:)?\/\//i.test(path) || path.startsWith('data:')) return path
  const base = trimBase(baseUrl)
  if (!base) return path
  return `${base}/${path.replace(/^\/+/, '')}`
}

async function readJson(resp: Response): Promise<any> {
  const text = await resp.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

/** 统一请求：带 x-token，解析 {code,data,msg}，返回 data */
async function cloudRequest<T>(cfg: CloudConfig, path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (cfg.token) headers.set('x-token', cfg.token)
  if (init.body !== undefined && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }

  let resp: Response
  try {
    resp = await fetch(`${trimBase(cfg.baseUrl)}${path}`, { ...init, headers })
  } catch {
    throw new Error('无法连接云服务，请检查地址与云服务 CORS 配置')
  }

  const data = await readJson(resp)
  if (resp.status === 401) {
    throw new Error(data?.msg || '云服务 Token 无效或已过期，请在系统配置中更新')
  }
  if (!resp.ok) {
    throw new Error(data?.msg || `请求失败 (HTTP ${resp.status})`)
  }
  if (data && typeof data.code === 'number' && data.code !== 0) {
    throw new Error(data.msg || '云服务返回错误')
  }
  return (data?.data ?? data) as T
}

function jsonInit(method: string, payload: unknown): RequestInit {
  return { method, body: JSON.stringify(payload) }
}

// ── WebRTC offer（成功体是引擎原始 JSON，没有 code 字段）──────────

export interface CloudOfferResponse {
  sdp: string
  type: RTCSdpType
  sessionid: string
  code?: number
  msg?: string
}

export async function cloudPostOffer(
  cfg: CloudConfig,
  body: { sdp: string; type: RTCSdpType } & Record<string, unknown>
): Promise<CloudOfferResponse> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (cfg.token) headers['x-token'] = cfg.token

  let resp: Response
  try {
    resp = await fetch(`${trimBase(cfg.baseUrl)}/stream/offer`, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    })
  } catch {
    throw new Error('无法连接云服务，请检查地址与云服务 CORS 配置')
  }

  const data = await readJson(resp)
  if (resp.status === 401) throw new Error(data?.msg || '云服务 Token 无效或已过期')
  if (!resp.ok) throw new Error(data?.msg || `建立连接失败 (HTTP ${resp.status})`)
  if (data?.sessionid) return data as CloudOfferResponse
  throw new Error(data?.msg || '建立连接失败')
}

// ── 归一化 ────────────────────────────────────────────────────

function parseJsonArray(value: unknown): any[] {
  if (Array.isArray(value)) return value
  if (typeof value !== 'string' || !value) return []
  try {
    const parsed = JSON.parse(value)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

/** SysAvatar → AdminAvatar */
function normalizeAvatar(raw: any): AdminAvatar {
  return {
    id: raw?.ID ?? raw?.id,
    avatar_id: raw?.avatarId ?? raw?.avatar_id ?? '',
    name: raw?.name ?? '',
    description: raw?.description ?? '',
    model_type: raw?.modelType ?? raw?.model_type ?? '',
    status: raw?.status ?? '',
    thumbnail: raw?.thumbnail ?? '',
    task_id: raw?.taskId ?? raw?.task_id ?? '',
    is_public: raw?.isPublic,
    created_at: raw?.CreatedAt ?? raw?.created_at ?? '',
    updated_at: raw?.UpdatedAt ?? raw?.updated_at ?? '',
  }
}

/** SysCustomAction → MultiavatarAction */
function normalizeAction(raw: any): MultiavatarAction {
  const config = parseJsonArray(raw?.multiavatarConfig ?? raw?.multiavatar_config)
  return {
    id: raw?.ID ?? raw?.id,
    name: raw?.name ?? '',
    avatar_id: raw?.avatarId ?? raw?.avatar_id ?? '',
    multiavatar_config: config.map((i: any): MultiavatarItem => ({
      avatarid: i?.avatarid ?? i?.avatar_id ?? '',
      desc: i?.desc ?? '',
      id: i?.id,
      imgcache_num: i?.imgcache_num,
    })),
    custom_config: parseJsonArray(raw?.customConfig ?? raw?.custom_config),
    description: raw?.description ?? '',
    created_at: raw?.CreatedAt ?? '',
    updated_at: raw?.UpdatedAt ?? '',
  }
}

// ── 形象管理 ──────────────────────────────────────────────────

export async function listCloudAvatars(cfg: CloudConfig): Promise<AdminAvatar[]> {
  const list = await cloudRequest<any[]>(cfg, '/avatar/list')
  return (list || []).map(normalizeAvatar)
}

/** 创建形象（上传视频并触发生成任务）；返回带用户前缀的 avatarId */
export async function createCloudAvatar(
  cfg: CloudConfig,
  form: FormData
): Promise<{ taskId: string; avatarId: string }> {
  return cloudRequest<{ taskId: string; avatarId: string }>(cfg, '/avatar/createTask', {
    method: 'POST',
    body: form,
  })
}

export async function updateCloudAvatar(
  cfg: CloudConfig,
  id: number,
  payload: { name: string; description: string }
): Promise<void> {
  await cloudRequest(cfg, '/avatar/update', jsonInit('PUT', { ID: id, ...payload }))
}

export async function deleteCloudAvatar(cfg: CloudConfig, id: number): Promise<void> {
  await cloudRequest(cfg, '/avatar/delete', jsonInit('DELETE', { id }))
}

export async function getCloudAvatarTask(cfg: CloudConfig, taskId: string): Promise<AvatarTask | null> {
  const raw = await cloudRequest<any>(cfg, `/avatar/task/${encodeURIComponent(taskId)}`)
  if (!raw) return null
  return {
    task_id: raw.taskId ?? taskId,
    model_type: raw.modelType ?? '',
    avatar_id: raw.avatarId ?? '',
    status: raw.status ?? '',
    progress: raw.progress ?? 0,
    error_msg: raw.errorMsg ?? '',
  }
}

// ── 动作编排 ──────────────────────────────────────────────────

export async function listCloudActions(cfg: CloudConfig): Promise<MultiavatarAction[]> {
  const list = await cloudRequest<any[]>(cfg, '/customAction/list')
  return (list || []).map(normalizeAction)
}

export interface CloudActionPayload {
  name: string
  description: string
  avatarId: string
  multiavatarConfigs: MultiavatarItem[]
  /** 动作素材配置：本应用不改动，编辑时原样回传避免清空 */
  customConfigs?: { audiotype: number; customVideoId: number; desc: string }[]
}

export async function createCloudAction(cfg: CloudConfig, payload: CloudActionPayload): Promise<void> {
  await cloudRequest(cfg, '/customAction/create', jsonInit('POST', payload))
}

export async function updateCloudAction(
  cfg: CloudConfig,
  id: number,
  payload: CloudActionPayload
): Promise<void> {
  await cloudRequest(cfg, '/customAction/update', jsonInit('PUT', { ID: id, ...payload }))
}

export async function deleteCloudAction(cfg: CloudConfig, id: number): Promise<void> {
  await cloudRequest(cfg, '/customAction/delete', jsonInit('DELETE', { id }))
}

// ── 连通性测试（浏览器直连，同时验证 Token 与 CORS）──────────────

export interface CloudTestResult {
  ok: boolean
  message: string
  latency_ms?: number
}

export async function testCloudConnection(cfg: CloudConfig): Promise<CloudTestResult> {
  if (!trimBase(cfg.baseUrl)) return { ok: false, message: '请先填写云服务 API 地址' }
  if (!cfg.token) return { ok: false, message: '请先填写云服务 Token' }

  const started = Date.now()
  try {
    const avatars = await listCloudAvatars(cfg)
    return {
      ok: true,
      message: `连接成功，可见 ${avatars.length} 个形象`,
      latency_ms: Date.now() - started,
    }
  } catch (err: any) {
    return { ok: false, message: err?.message || '连接失败' }
  }
}
