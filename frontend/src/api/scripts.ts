import client from './client'
import type { Script } from '@/types'

export async function getScripts(params?: { enabled_only?: boolean; type_filter?: string }): Promise<Script[]> {
  const { data } = await client.get('/api/scripts', { params })
  return data
}

export async function createScript(payload: { title: string; type: string; content: string; tags: string[] }): Promise<Script> {
  const { data } = await client.post('/api/scripts', payload)
  return data
}

export async function updateScript(id: number, payload: Partial<Script>): Promise<Script> {
  const { data } = await client.put(`/api/scripts/${id}`, payload)
  return data
}

export async function deleteScript(id: number): Promise<void> {
  await client.delete(`/api/scripts/${id}`)
}

/** AI 泛化：把文字话术改写成变量模板并保存，同时返回解析示例 */
export async function generalizeScript(id: number): Promise<{ code: number; script: Script; samples: string[] }> {
  const { data } = await client.post(`/api/scripts/${id}/generalize`, null, { timeout: 120000 })
  return data
}

export async function toggleScript(id: number): Promise<{ enabled: boolean }> {
  const { data } = await client.post(`/api/scripts/${id}/toggle`)
  return data
}

/** 按传入的 id 顺序重排话术（顺序模式按此轮转） */
export async function reorderScripts(ids: number[]): Promise<void> {
  await client.post('/api/scripts/reorder', { ids })
}

/** 音频话术的试听地址（<audio src> 直接引用；相对路径在开发走 Vite 代理，打包后由后端提供） */
export function scriptFileUrl(scriptId: number): string {
  return `/api/scripts/${scriptId}/file`
}

export async function uploadFile(scriptId: number, file: File): Promise<{ file_path: string }> {
  const form = new FormData()
  form.append('script_id', String(scriptId))
  form.append('file', file)
  const { data } = await client.post('/api/scripts/upload-file', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  })
  return data
}

export interface ImportAudioFailure {
  /** 原始文件名 */
  file: string
  reason: string
}

export interface ImportAudioResult {
  code: number
  total: number
  imported: number
  failed: ImportAudioFailure[]
}

/**
 * 批量导入音频话术：标题由后端取文件名（去扩展名）。
 * files 的顺序即追加顺序，调用方需先按文件名自然排序。
 */
export async function importAudioScripts(
  files: File[],
  onProgress?: (percent: number) => void,
): Promise<ImportAudioResult> {
  const form = new FormData()
  for (const file of files) form.append('files', file, file.name)
  const { data } = await client.post('/api/scripts/import-audio', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 300000, // 大批量音频远大于默认 30s
    onUploadProgress: (event) => {
      if (!onProgress || !event.total) return
      // 上传完成 ≠ 服务端保存完成，先封顶 99，响应返回后再置 100
      onProgress(Math.min(99, Math.round((event.loaded / event.total) * 100)))
    },
  })
  return data
}
