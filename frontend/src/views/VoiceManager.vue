<template>
  <div>
    <PageTitle
      eyebrow="VOICE LIBRARY"
      title="音色管理"
      description="上传参考音频建立专属音色，直播时在控制台选择后即可用于语音合成。"
    >
      <template #actions>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon> 添加音色
        </el-button>
      </template>
    </PageTitle>

    <!-- 音色克隆依赖本地 TTS 服务；未启用时直播不会使用这里的音色 -->
    <el-alert
      v-if="ttsEnabled !== true"
      type="warning"
      :closable="false"
      show-icon
      style="margin-bottom: 12px"
    >
      <template #title>音色必须启用「本地 TTS 服务」后才生效</template>
      <template #default>
        请到「系统配置 → TTS 本地服务」启用服务；未启用时直播会使用 LiveTalking 默认语音。
        <el-link type="primary" style="margin-left: 6px" @click="goSettings">去配置</el-link>
      </template>
    </el-alert>

    <section class="panel">
      <div class="panel-heading">
        <div>
          <h2>我的音色</h2>
          <p>共 {{ store.voices.length }} 个音色 · 仅支持 wav 参考音频</p>
        </div>
        <el-button size="small" :loading="store.loading" @click="store.fetchAll()">刷新</el-button>
      </div>

      <div v-loading="store.loading" class="voice-body">
        <el-empty
          v-if="!store.loading && !store.voices.length"
          description="还没有音色，点击右上角「添加音色」"
          :image-size="80"
        />

        <div v-else class="voice-grid">
          <div
            v-for="v in store.voices"
            :key="v.id"
            class="voice-row"
            :class="{ playing: playingId === v.id }"
          >
            <button
              class="voice-play"
              :disabled="!v.file_path"
              :title="v.file_path ? '试听' : '无音频文件'"
              @click="handlePlay(v)"
            >
              <el-icon :size="14">
                <component :is="playingId === v.id ? 'VideoPause' : 'VideoPlay'" />
              </el-icon>
            </button>

            <div class="voice-main">
              <div class="voice-title">
                <b>{{ v.name }}</b>
                <span v-if="!v.file_path" class="voice-badge muted">无音频</span>
                <span v-else-if="v.ref_text" class="voice-badge">含参考文本</span>
              </div>
              <p class="voice-desc">{{ v.description || '暂无描述' }}</p>
              <p v-if="v.ref_text" class="voice-ref">参考文本：{{ v.ref_text }}</p>
            </div>

            <div class="voice-actions">
              <el-button size="small" text @click="openEdit(v)">编辑</el-button>
              <el-button size="small" type="danger" text @click="handleDelete(v.id)">删除</el-button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 新增 / 编辑音色 -->
    <el-dialog v-model="dialogVisible" :title="editingId === null ? '添加音色' : '编辑音色'" width="480px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" placeholder="例如：温柔女声" maxlength="200" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="音色特点、适用场景等" />
        </el-form-item>
        <el-form-item label="参考文本">
          <el-input
            v-model="form.ref_text"
            type="textarea"
            :rows="3"
            placeholder="音频样本对应的文字内容，用于音色克隆"
          />
        </el-form-item>
        <!-- 音频只在新增时上传，之后不再替换；仅支持 wav -->
        <el-form-item v-if="editingId === null" label="音频" required>
          <el-upload
            :before-upload="handleFileSelect"
            :show-file-list="!!selectedFile"
            :file-list="mediaFileList"
            accept=".wav,audio/wav,audio/x-wav"
          >
            <el-button type="primary" plain>选择音频文件</el-button>
          </el-upload>
          <div style="color: #8390a5; font-size: 11px; line-height: 1.6">
            仅支持 wav 格式（音色克隆的参考音频）
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>

    <!-- 试听用的音频元素，全列表共用一个 -->
    <audio ref="audioEl" @ended="playingId = null" @error="onPlayError" />
  </div>
</template>

<script setup lang="ts">
import { onActivated, onDeactivated, computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { useVoicesStore } from '@/stores/voices'
import { createVoice, deleteVoice, updateVoice, voiceFileUrl } from '@/api/voices'
import { getSettings } from '@/api/settings'
import PageTitle from '@/components/layout/PageTitle.vue'
import type { Voice } from '@/types'

const store = useVoicesStore()
const router = useRouter()
/** 本地 TTS 是否启用：未启用时音色不会生效，页面顶部给出提示 */
const ttsEnabled = ref<boolean | null>(null)

function goSettings() {
  router.push('/settings')
}

const audioEl = ref<HTMLAudioElement>()
/** 正在试听的音色 id，null 表示没有在播 */
const playingId = ref<number | null>(null)

const dialogVisible = ref(false)
/** 编辑中的音色 id，null 表示新增 */
const editingId = ref<number | null>(null)
const submitting = ref(false)
const form = reactive({ name: '', description: '', ref_text: '' })
/** 新增时选中的音频文件 */
const selectedFile = ref<File | null>(null)

const mediaFileList = computed(() => {
  if (!selectedFile.value) return []
  return [{ name: selectedFile.value.name, uid: 1 }]
})

function handleFileSelect(file: UploadFile) {
  // accept 属性只是过滤选择框，用户仍可强选其它格式，这里再拦一次
  if (!file.name.toLowerCase().endsWith('.wav')) {
    ElMessage.warning('只支持 wav 格式的音频文件')
    return false
  }
  selectedFile.value = file as unknown as File
  return false
}

// 视图被 keep-alive 缓存，用 onActivated 让列表和 TTS 启用状态保持一致
onActivated(async () => {
  await Promise.allSettled([
    store.fetchAll(),
    getSettings().then((s) => {
      ttsEnabled.value = s.tts_enabled
    }),
  ])
})
// 切走时停掉试听，避免在后台继续响
onDeactivated(stopPlay)

function openCreate() {
  editingId.value = null
  form.name = ''
  form.description = ''
  form.ref_text = ''
  selectedFile.value = null
  dialogVisible.value = true
}

function openEdit(row: Voice) {
  editingId.value = row.id
  form.name = row.name
  form.description = row.description
  form.ref_text = row.ref_text
  dialogVisible.value = true
}

async function handleSubmit() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写音色名称')
    return
  }
  if (editingId.value === null && !selectedFile.value) {
    ElMessage.warning('请选择音频文件')
    return
  }
  submitting.value = true
  try {
    if (editingId.value === null) {
      await createVoice({
        name: form.name.trim(),
        description: form.description,
        ref_text: form.ref_text,
        file: selectedFile.value as File,
      })
      ElMessage.success('已添加')
    } else {
      await updateVoice(editingId.value, {
        name: form.name.trim(),
        description: form.description,
        ref_text: form.ref_text,
      })
      ElMessage.success('已保存')
    }
    dialogVisible.value = false
    await store.fetchAll()
  } catch {
    // error handled by interceptor
  } finally {
    submitting.value = false
  }
}

async function handleDelete(id: number) {
  try {
    await ElMessageBox.confirm('确认删除该音色？', '提示', { type: 'warning' })
    if (playingId.value === id) stopPlay() // 文件将被删除，先停下试听
    await deleteVoice(id)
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
async function handlePlay(row: Voice) {
  const el = audioEl.value
  if (!el) return

  if (playingId.value === row.id) {
    stopPlay()
    return
  }

  stopPlay()
  el.src = voiceFileUrl(row.id)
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
</script>

<style scoped>
.panel {
  padding: 18px;
}

.voice-body {
  min-height: 140px;
}

.voice-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
  gap: 8px;
}

.voice-row {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 11px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
  transition: border-color 0.12s, background 0.12s;
}
.voice-row:hover {
  border-color: var(--el-color-primary-light-7);
  background: #fafbff;
}
.voice-row.playing {
  border-color: var(--el-color-primary-light-5);
  background: var(--blue-soft);
}

/* 圆形播放键，对应原型声音列表里的试听按钮 */
.voice-play {
  flex: none;
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--blue);
  cursor: pointer;
  transition: background 0.12s, border-color 0.12s;
}
.voice-play:hover:not(:disabled) {
  background: var(--blue-soft);
  border-color: var(--el-color-primary-light-5);
}
.voice-play:disabled {
  color: #c2cad9;
  cursor: not-allowed;
}

.voice-main {
  flex: 1;
  min-width: 0;
}

.voice-title {
  display: flex;
  align-items: center;
  gap: 7px;
}
.voice-title b {
  font-size: 12px;
  font-weight: 650;
  color: var(--ink);
}

.voice-badge {
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--blue-soft);
  color: var(--blue-ink);
  font-size: 9px;
  font-weight: 600;
}
.voice-badge.muted {
  background: var(--slate-soft);
  color: var(--muted);
}

.voice-desc {
  margin: 4px 0 0;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.voice-ref {
  margin: 4px 0 0;
  font-size: 10px;
  color: #99a4b4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.voice-actions {
  flex: none;
  display: flex;
  align-items: center;
}
</style>
