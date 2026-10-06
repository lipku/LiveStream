<template>
  <div>
    <h1 style="margin: 0 0 20px 0; font-size: 22px">话术管理</h1>
    <el-card style="margin-bottom: 20px">
      <template #header><span><el-icon><Plus /></el-icon> 添加话术</span></template>
      <ScriptForm @created="onCreated" />
    </el-card>
    <el-card>
      <template #header>
        <span><el-icon><Document /></el-icon> 话术列表</span>
        <el-button size="small" style="float: right" @click="store.fetchAll()" :loading="store.loading">
          刷新
        </el-button>
      </template>
      <el-table :data="store.scripts" stripe v-loading="store.loading" style="width: 100%">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="title" label="标题" min-width="150" />
        <el-table-column label="类型" width="80">
          <template #default="{ row }">
            <el-tag :type="row.type === 'audio' ? 'warning' : row.type === 'video' ? 'danger' : ''" size="small">
              {{ typeLabel(row.type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="内容预览" min-width="200">
          <template #default="{ row }">
            <span style="font-size: 13px; color: #666">{{ row.content?.slice(0, 80) || row.file_path || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="播放次数" width="80" prop="play_count" />
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-switch
              :model-value="row.enabled"
              @change="handleToggle(row)"
              size="small"
            />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button size="small" type="danger" @click="handleDelete(row.id)" text>删除</el-button>

            <!-- 音频话术：试听（文件由后端 /api/scripts/{id}/file 提供） -->
            <el-button
              v-if="row.type === 'audio'"
              size="small"
              type="primary"
              text
              :disabled="!row.file_path"
              @click="handlePlay(row)"
            >
              {{ playingId === row.id ? '停止' : '播放' }}
            </el-button>

            <!-- 视频话术与尚未上传文件的文字话术：维持上传 -->
            <el-upload
              v-else-if="row.type === 'video' || !row.content"
              :show-file-list="false"
              :before-upload="(f: UploadFile) => handleUpload(row.id, f)"
              :accept="row.type === 'video' ? 'video/*' : 'audio/*'"
              style="display: inline-block; margin-left: 4px"
            >
              <el-button size="small" type="primary" text>
                {{ row.type === 'video' ? '上传视频' : '上传音频' }}
              </el-button>
            </el-upload>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 试听用的音频元素，全列表共用一个 -->
    <audio ref="audioEl" @ended="playingId = null" @error="onPlayError" />
  </div>
</template>

<script setup lang="ts">
import { onActivated, onDeactivated, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { useScriptsStore } from '@/stores/scripts'
import { deleteScript, scriptFileUrl, toggleScript, uploadFile } from '@/api/scripts'
import type { Script } from '@/types'
import ScriptForm from '@/components/scripts/ScriptForm.vue'

const store = useScriptsStore()

const audioEl = ref<HTMLAudioElement>()
/** 正在试听的话术 id，null 表示没有在播 */
const playingId = ref<number | null>(null)

// 视图被 keep-alive 缓存，用 onActivated 让列表和地址保持一致
onActivated(() => store.fetchAll())
// 切走时停掉试听，避免在后台继续响
onDeactivated(stopPlay)

const TYPE_LABELS: Record<string, string> = { text: '文字', audio: '音频', video: '视频' }
function typeLabel(t: string): string { return TYPE_LABELS[t] || t }

async function onCreated() {
  await store.fetchAll()
}

async function handleToggle(row: any) {
  try {
    const result = await toggleScript(row.id)
    row.enabled = result.enabled
  } catch {
    // error handled by interceptor
  }
}

async function handleDelete(id: number) {
  try {
    await ElMessageBox.confirm('确认删除？', '提示', { type: 'warning' })
    if (playingId.value === id) stopPlay() // 文件已删，先停下试听
    await deleteScript(id)
    ElMessage.success('已删除')
    await store.fetchAll()
  } catch {
    // cancelled or error
  }
}

function stopPlay() {
  const el = audioEl.value
  if (el) {
    el.pause()
    el.removeAttribute('src')
    el.load()
  }
  playingId.value = null
}

/** 播放 / 停止试听；同一时刻只播一条 */
async function handlePlay(row: Script) {
  const el = audioEl.value
  if (!el) return

  if (playingId.value === row.id) {
    stopPlay()
    return
  }

  stopPlay()
  el.src = scriptFileUrl(row.id)
  try {
    await el.play()
    playingId.value = row.id
  } catch {
    // error 事件里已提示，这里只兜底 play() 被拒绝（如浏览器自动播放策略）
    playingId.value = null
  }
}

function onPlayError() {
  if (playingId.value !== null) {
    ElMessage.error('音频播放失败，文件可能已被删除')
  }
  stopPlay()
}

async function handleUpload(scriptId: number, file: UploadFile) {
  try {
    await uploadFile(scriptId, file as unknown as File)
    ElMessage.success('文件已上传')
    await store.fetchAll()
  } catch {
    // error handled
  }
  return false
}
</script>
