import client from './client'
import type { KnowledgeDoc, KnowledgeQAResult } from '@/types'

export async function getDocuments(): Promise<KnowledgeDoc[]> {
  const { data } = await client.get('/api/knowledge/documents')
  return data
}

export async function createDocument(payload: { title: string; content: string; source_type: string }): Promise<KnowledgeDoc> {
  const { data } = await client.post('/api/knowledge/documents', payload)
  return data
}

export async function uploadDocument(title: string, file: File): Promise<{ id: number }> {
  const form = new FormData()
  form.append('title', title)
  form.append('file', file)
  const { data } = await client.post('/api/knowledge/documents/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
  })
  return data
}

export async function deleteDocument(id: number): Promise<void> {
  await client.delete(`/api/knowledge/documents/${id}`)
}

/** 清空知识库：删除全部文档、上传文件与向量索引 */
export async function clearDocuments(): Promise<{ deleted: number; removed_files: number }> {
  const { data } = await client.delete('/api/knowledge/documents')
  return data
}

/** 知识库问答测试：返回检索片段 + 生成回答（不写入对话记忆） */
export async function testKnowledgeQA(payload: { query: string; k?: number }): Promise<KnowledgeQAResult> {
  const { data } = await client.post('/api/knowledge/test', payload)
  return data
}

export async function rebuildIndex(): Promise<void> {
  await client.post('/api/knowledge/rebuild')
}
