/**
 * LiveTalking 管理接口客户端（形象管理 / 动作编排）
 *
 * 前端用设置里的 livetalking_base_url 直连 LiveTalking，与 postOffer 一致，
 * 不经后端代理（LiveTalking 已开启 CORS）。
 */

import type { AdminAvatar, AvatarTask, MultiavatarAction, MultiavatarItem } from '@/types'

function base(baseUrl: string): string {
  return baseUrl.replace(/\/$/, '')
}

/** 统一处理 LiveTalking 的 {code, msg, data} 响应格式 */
async function request<T>(baseUrl: string, path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${base(baseUrl)}${path}`, init)

  let data: any = null
  try {
    data = await resp.json()
  } catch {
    // 非 JSON 响应（如网关错误页），下面按 HTTP 状态报错
  }

  if (!resp.ok || !data || data.code !== 0) {
    throw new Error(data?.msg || `请求失败 (HTTP ${resp.status})`)
  }
  return data.data as T
}

function jsonInit(method: string, payload: unknown): RequestInit {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }
}

// ── 形象管理 ──────────────────────────────────────────────────

export interface AvatarPayload {
  avatar_id: string
  name?: string
  description?: string
  model_type?: string
  /** pending / completed / failed */
  status?: string
}

export async function listAvatars(baseUrl: string): Promise<AdminAvatar[]> {
  const data = await request<{ avatars: AdminAvatar[] }>(baseUrl, '/api/admin/avatars')
  return data.avatars || []
}

export async function createAvatar(baseUrl: string, payload: AvatarPayload): Promise<void> {
  await request(baseUrl, '/api/admin/avatars', jsonInit('POST', payload))
}

export async function updateAvatar(
  baseUrl: string,
  avatarId: string,
  payload: Partial<AvatarPayload>
): Promise<void> {
  await request(
    baseUrl,
    `/api/admin/avatars/${encodeURIComponent(avatarId)}`,
    jsonInit('PUT', payload)
  )
}

export async function deleteAvatar(baseUrl: string, avatarId: string): Promise<void> {
  await request(baseUrl, `/api/admin/avatars/${encodeURIComponent(avatarId)}`, {
    method: 'DELETE',
  })
}

/** 缩略图地址（可直接用于 <img src>） */
export function avatarThumbnailUrl(baseUrl: string, avatarId: string): string {
  return `${base(baseUrl)}/api/admin/avatars/${encodeURIComponent(avatarId)}/thumbnail`
}

// ── 形象生成任务 ──────────────────────────────────────────────

/** 上传视频触发生成任务，返回 task_id */
export async function createAvatarTask(baseUrl: string, form: FormData): Promise<string> {
  const data = await request<{ task_id: string }>(baseUrl, '/api/avatar/task', {
    method: 'POST',
    body: form,
  })
  return data.task_id
}

/**
 * 查询任务状态。
 * 网络/HTTP 异常直接抛出（调用方稍后重试）；任务已被清理时返回 null。
 */
export async function getAvatarTask(baseUrl: string, taskId: string): Promise<AvatarTask | null> {
  const resp = await fetch(`${base(baseUrl)}/api/avatar/task/${encodeURIComponent(taskId)}`)
  const data = await resp.json()
  if (data.code !== 0) return null
  return data.data as AvatarTask
}

/** 列出所有生成任务（用于刷新页面后恢复未完成的轮询） */
export async function listAvatarTasks(baseUrl: string): Promise<AvatarTask[]> {
  const data = await request<{ tasks: AvatarTask[] }>(baseUrl, '/api/avatar/tasks')
  return data.tasks || []
}

// ── 动作编排 ──────────────────────────────────────────────────

export interface MultiavatarPayload {
  name: string
  avatar_id: string
  multiavatar_config: MultiavatarItem[]
  description?: string
}

export async function listMultiavatar(baseUrl: string): Promise<MultiavatarAction[]> {
  const data = await request<{ actions: MultiavatarAction[] }>(baseUrl, '/api/admin/multiavatar')
  return data.actions || []
}

export async function createMultiavatar(
  baseUrl: string,
  payload: MultiavatarPayload
): Promise<number> {
  const data = await request<{ id: number }>(baseUrl, '/api/admin/multiavatar', jsonInit('POST', payload))
  return data.id
}

export async function updateMultiavatar(
  baseUrl: string,
  id: number,
  payload: MultiavatarPayload
): Promise<void> {
  await request(baseUrl, `/api/admin/multiavatar/${id}`, jsonInit('PUT', payload))
}

export async function deleteMultiavatar(baseUrl: string, id: number): Promise<void> {
  await request(baseUrl, `/api/admin/multiavatar/${id}`, { method: 'DELETE' })
}
