<template>
  <div>
    <h1 style="margin: 0 0 20px 0; font-size: 22px">音色管理</h1>

    <el-card>
      <template #header>
        <span><el-icon><Microphone /></el-icon> 音色列表</span>
        <el-button size="small" type="primary" style="float: right" @click="openCreate">
          添加音色
        </el-button>
        <el-button size="small" style="float: right; margin-right: 8px" @click="store.fetchAll()" :loading="store.loading">
          刷新
        </el-button>
      </template>

      <div v-loading="store.loading">
        <el-empty v-if="!store.voices.length" description="还没有音色，点击右上角「添加音色」" />
        <div v-else class="voice-grid">
          <el-card v-for="v in store.voices" :key="v.id" shadow="hover">
            <template #header>
              <div style="display: flex; align-items: center; justify-content: space-between; gap: 8px">
                <span style="font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap">
                  {{ v.name }}
                </span>
                <el-tag :type="v.file_path ? 'success' : 'info'" size="small" style="flex: none">
                  {{ v.file_path ? '已上传' : '无音频' }}
                </el-tag>
              </div>
            </template>

            <div class="voice-field">
              <span class="voice-label">描述</span>
              <div class="voice-value">{{ v.description || '-' }}</div>
            </div>
            <div class="voice-field">
              <span class="voice-label">参考文本</span>
              <div class="voice-value">{{ v.ref_text || '-' }}</div>
            </div>

            <div style="margin-top: 12px; display: flex; align-items: center">
              <!-- 试听（文件由后端 /api/voices/{id}/file 提供） -->
              <el-button
                size="small"
                type="primary"
                text
                :disabled="!v.file_path"
                @click="handlePlay(v)"
              >
                {{ playingId === v.id ? '停止' : '试听' }}
              </el-button>
              <el-button size="small" text @click="openEdit(v)">编辑</el-button>
              <el-button size="small" type="danger" text @click="handleDelete(v.id)">删除</el-button>
            </div>
          </el-card>
        </div>
      </div>
    </el-card>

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
          <div style="color: #909399; font-size: 12px; line-height: 1.6">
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
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { useVoicesStore } from '@/stores/voices'
import { createVoice, deleteVoice, updateVoice, voiceFileUrl } from '@/api/voices'
import type { Voice } from '@/types'

const store = useVoicesStore()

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

// 视图被 keep-alive 缓存，用 onActivated 让列表和地址保持一致
onActivated(() => store.fetchAll())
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
.voice-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}

.voice-field {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 13px;
  line-height: 1.5;
}

.voice-label {
  flex: none;
  color: #909399;
}

.voice-value {
  color: #606266;
  white-space: pre-wrap;
  word-break: break-word;
  /* 收起过长内容，保持卡片高度一致；完整内容可在「编辑」里查看 */
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
