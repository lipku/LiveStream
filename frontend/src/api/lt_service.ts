/**
 * 数字人服务统一出口（本地 LiveTalking / 云服务）
 *
 * 视图与 store 只调用这一层：
 *   - 运行时：offer（本地 /offer，云端 /stream/offer + x-token）
 *   - 管理：形象管理、动作编排（路径与字段名按模式映射，返回同一套类型）
 *
 * 两套接口语义一致，差异集中在这里，业务代码无需区分模式。
 */

import {
  createMultiavatar,
  createAvatarWithVideo as localCreateAvatarWithVideo,
  deleteAvatar as localDeleteAvatar,
  deleteMultiavatar,
  getAvatarTask as localGetAvatarTask,
  listAvatarTasks as localListAvatarTasks,
  listAvatars as localListAvatars,
  listMultiavatar,
  updateAvatar as localUpdateAvatar,
  updateMultiavatar,
} from './local'
import { postOffer as localPostOffer, type OfferResponse } from './livetalking'
import {
  cloudPostOffer,
  createCloudAction,
  createCloudAvatar,
  deleteCloudAction,
  deleteCloudAvatar,
  getCloudAvatarTask,
  listCloudActions,
  listCloudAvatars,
  resolveCloudAssetUrl,
  updateCloudAction,
  updateCloudAvatar,
  type CloudConfig,
} from './cloud'
import type { AdminAvatar, AvatarTask, MultiavatarAction, MultiavatarItem, OfferParams } from '@/types'

export interface LtServiceConfig {
  mode: 'local' | 'cloud'
  /** 本地为引擎地址，云端为云服务 API 根地址 */
  baseUrl: string
  /** 仅云端使用 */
  token: string
}

function isCloud(cfg: LtServiceConfig): boolean {
  return cfg.mode === 'cloud'
}

function cloudCfg(cfg: LtServiceConfig): CloudConfig {
  return { baseUrl: cfg.baseUrl, token: cfg.token }
}

// ── 形象管理 ──────────────────────────────────────────────────

export interface AvatarCreateInput {
  avatarId: string
  name: string
  description: string
  modelType: string
  video: File
  /** ultralight：源视频是否已是闭嘴帧（云端字段名 isSilence） */
  isSilence?: boolean
  /** ultralight：模型权重文件（云端字段名 checkpoint） */
  checkpoint?: File | null
  /** 本地引擎的生成尺寸；云端由服务端按模型决定，不使用 */
  imgSize?: number
}

export async function listAvatars(cfg: LtServiceConfig): Promise<AdminAvatar[]> {
  return isCloud(cfg) ? listCloudAvatars(cloudCfg(cfg)) : localListAvatars(cfg.baseUrl)
}

/** 创建形象并触发生成任务（本地/云端都是一步创建 + 轮询任务） */
export async function createAvatarWithVideo(
  cfg: LtServiceConfig,
  input: AvatarCreateInput
): Promise<{ taskId: string; avatarId: string }> {
  if (isCloud(cfg)) {
    const form = new FormData()
    form.append('avatarId', input.avatarId)
    form.append('name', input.name)
    form.append('description', input.description)
    form.append('modelType', input.modelType)
    if (input.modelType === 'ultralight') {
      form.append('isSilence', String(input.isSilence ?? true))
      form.append('faceDetector', 'human')
    }
    if (input.checkpoint) form.append('checkpoint', input.checkpoint)
    form.append('video', input.video)
    const { taskId, avatarId } = await createCloudAvatar(cloudCfg(cfg), form)
    return { taskId, avatarId }
  }

  const form = new FormData()
  form.append('avatar_id', input.avatarId)
  form.append('name', input.name)
  form.append('description', input.description)
  form.append('model', input.modelType)
  form.append('img_size', String(input.imgSize ?? 256))
  if (input.modelType === 'ultralight') {
    form.append('is_silence', String(input.isSilence ?? true))
    if (input.checkpoint) form.append('checkpoint_file', input.checkpoint)
  }
  form.append('video_file', input.video)
  const data = await localCreateAvatarWithVideo(cfg.baseUrl, form)
  return { taskId: data.task_id || '', avatarId: data.avatar_id || input.avatarId }
}

export async function updateAvatar(
  cfg: LtServiceConfig,
  avatar: AdminAvatar,
  payload: { name: string; description: string }
): Promise<void> {
  if (isCloud(cfg)) {
    if (!avatar.id) throw new Error('该形象缺少云端记录 ID，无法更新')
    await updateCloudAvatar(cloudCfg(cfg), avatar.id, payload)
    return
  }
  await localUpdateAvatar(cfg.baseUrl, avatar.avatar_id, payload)
}

export async function deleteAvatar(cfg: LtServiceConfig, avatar: AdminAvatar): Promise<void> {
  if (isCloud(cfg)) {
    if (!avatar.id) throw new Error('该形象缺少云端记录 ID，无法删除')
    await deleteCloudAvatar(cloudCfg(cfg), avatar.id)
    return
  }
  await localDeleteAvatar(cfg.baseUrl, avatar.avatar_id)
}

export async function getAvatarTask(cfg: LtServiceConfig, taskId: string): Promise<AvatarTask | null> {
  return isCloud(cfg) ? getCloudAvatarTask(cloudCfg(cfg), taskId) : localGetAvatarTask(cfg.baseUrl, taskId)
}

/** 未完成的任务列表：本地有专门的接口，云端用形象列表里 pending/running 的记录合成 */
export async function listAvatarTasks(cfg: LtServiceConfig, avatars: AdminAvatar[]): Promise<AvatarTask[]> {
  if (!isCloud(cfg)) return localListAvatarTasks(cfg.baseUrl)
  return avatars
    .filter((a) => (a.status === 'pending' || a.status === 'running') && a.task_id)
    .map((a) => ({
      task_id: a.task_id as string,
      model_type: a.model_type,
      avatar_id: a.avatar_id,
      status: a.status,
      progress: 0,
      error_msg: '',
    }))
}

/**
 * 缩略图地址。
 *
 * 本地引擎与云服务的本地存储都返回「地址不变」的缩略图，生成完成后需要靠
 * updated_at 作为版本参数让 el-image 真正重取；云服务用 OSS 时返回带签名的
 * 绝对地址，追加查询参数会破坏签名，必须原样使用。
 */
export function avatarThumbUrl(cfg: LtServiceConfig, avatar: AdminAvatar): string {
  const src = avatar.thumbnail
  if (!src) return ''

  const isAbsolute = /^(https?:)?\/\//i.test(src)
  const url = isCloud(cfg) ? resolveCloudAssetUrl(cfg.baseUrl, src) : src

  // 带签名的绝对地址不能加参数
  if (isAbsolute) return url
  const v = avatar.updated_at || avatar.status || ''
  return v ? `${url}?v=${encodeURIComponent(v)}` : url
}

// ── 动作编排 ──────────────────────────────────────────────────

export interface ActionSaveInput {
  /** 有值表示编辑 */
  id?: number
  name: string
  description: string
  /** 待机形象 avatar_id */
  avatarId: string
  multiavatar: MultiavatarItem[]
  /** 云端已有编排的动作素材配置，编辑时原样回传，避免被清空 */
  existingCustomConfig?: any[]
}

export async function listActions(cfg: LtServiceConfig): Promise<MultiavatarAction[]> {
  return isCloud(cfg) ? listCloudActions(cloudCfg(cfg)) : listMultiavatar(cfg.baseUrl)
}

export async function saveAction(cfg: LtServiceConfig, input: ActionSaveInput): Promise<void> {
  if (isCloud(cfg)) {
    const customConfigs = (input.existingCustomConfig || [])
      .filter((c) => c && c.id)
      .map((c) => ({
        audiotype: c.audiotype ?? 0,
        customVideoId: c.id,
        desc: c.desc || '',
      }))
    const payload = {
      name: input.name,
      description: input.description,
      avatarId: input.avatarId,
      multiavatarConfigs: input.multiavatar,
      customConfigs,
    }
    if (input.id) {
      await updateCloudAction(cloudCfg(cfg), input.id, payload)
    } else {
      await createCloudAction(cloudCfg(cfg), { ...payload, customConfigs: [] })
    }
    return
  }

  const payload = {
    name: input.name,
    avatar_id: input.avatarId,
    multiavatar_config: input.multiavatar,
    description: input.description,
  }
  if (input.id) {
    await updateMultiavatar(cfg.baseUrl, input.id, payload)
  } else {
    await createMultiavatar(cfg.baseUrl, payload)
  }
}

export async function deleteAction(cfg: LtServiceConfig, id: number): Promise<void> {
  if (isCloud(cfg)) {
    await deleteCloudAction(cloudCfg(cfg), id)
    return
  }
  await deleteMultiavatar(cfg.baseUrl, id)
}

// ── WebRTC 建连 ──────────────────────────────────────────────

export async function postOffer(
  cfg: LtServiceConfig,
  body: { sdp: string; type: RTCSdpType } & OfferParams
): Promise<OfferResponse> {
  if (isCloud(cfg)) {
    return cloudPostOffer(cloudCfg(cfg), body as any)
  }
  return localPostOffer(cfg.baseUrl, body)
}
