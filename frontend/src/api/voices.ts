import client from './client'
import type { Voice } from '@/types'

export async function getVoices(): Promise<Voice[]> {
  const { data } = await client.get('/api/voices')
  return data
}

export async function createVoice(payload: {
  name: string
  description: string
  ref_text: string
  file: File
}): Promise<Voice> {
  const form = new FormData()
  form.append('name', payload.name)
  form.append('description', payload.description)
  form.append('ref_text', payload.ref_text)
  form.append('file', payload.file)
  const { data } = await client.post('/api/voices', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  })
  return data
}

export async function updateVoice(id: number, payload: Partial<Voice>): Promise<Voice> {
  const { data } = await client.put(`/api/voices/${id}`, payload)
  return data
}

export async function deleteVoice(id: number): Promise<void> {
  await client.delete(`/api/voices/${id}`)
}

/** 音色试听地址（<audio src> 直接引用；相对路径开发走 Vite 代理，打包后由后端提供） */
export function voiceFileUrl(voiceId: number): string {
  return `/api/voices/${voiceId}/file`
}
