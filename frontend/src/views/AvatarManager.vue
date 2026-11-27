<template>
  <div>
    <PageTitle
      eyebrow="DIGITAL HUMAN"
      title="形象管理"
      description="上传形象视频生成数字人。生成任务在 LiveTalking 引擎侧执行，可离开页面稍后回来查看进度。"
    >
      <template #actions>
        <el-button :loading="store.loading" @click="reload(true)">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon> 新建形象
        </el-button>
      </template>
    </PageTitle>

    <p class="list-meta">
      数据来自 LiveTalking（{{ livestream.ltBaseUrl }}），共 {{ store.avatars.length }} 个形象
    </p>

    <el-empty
      v-if="!store.loading && !store.avatars.length"
      description="还没有形象，点击「新建形象」上传视频生成"
    />

    <el-row :gutter="16">
      <el-col
        v-for="a in store.avatars"
        :key="a.avatar_id"
        :xs="24"
        :sm="12"
        :md="8"
        :lg="6"
        style="margin-bottom: 16px"
      >
        <el-card class="avatar-card" :body-style="{ padding: '0' }">
          <el-image
            class="avatar-card__thumb"
            :src="thumbUrl(a)"
            fit="cover"
            lazy
          >
            <template #placeholder>
              <div class="avatar-card__ph"><el-icon :size="28"><Picture /></el-icon></div>
            </template>
            <template #error>
              <div class="avatar-card__ph"><el-icon :size="28"><Picture /></el-icon></div>
            </template>
          </el-image>

          <div class="avatar-card__body">
            <div class="avatar-card__title">
              <span class="avatar-card__name">{{ a.name || a.avatar_id }}</span>
              <span class="status-pill" :class="statusPill(a.status)"><i />{{ statusLabel(a.status) }}</span>
            </div>
            <div class="avatar-card__meta">
              <code>{{ a.avatar_id }}</code>
              <el-tag
                v-if="a.model_type"
                size="small"
                type="info"
                effect="plain"
                :title="a.model_type"
              >
                {{ modelLabel(a.model_type) }}
              </el-tag>
              <el-tag
                v-if="isCommercialModel(a.model_type)"
                size="small"
                type="warning"
                effect="plain"
              >
                商用版
              </el-tag>
            </div>
            <div v-if="progress[a.avatar_id] !== undefined" style="margin-top: 8px">
              <el-progress :percentage="progress[a.avatar_id]" :stroke-width="6" />
            </div>
            <div v-else-if="a.description" class="avatar-card__desc">{{ a.description }}</div>
            <div v-else class="avatar-card__desc avatar-card__desc--empty">暂无描述</div>
          </div>

          <div class="avatar-card__actions">
            <el-button
              size="small"
              type="primary"
              :disabled="!canUse(a)"
              @click="handleUse(a)"
            >
              使用
            </el-button>
            <el-button size="small" @click="openEdit(a)">编辑</el-button>
            <el-button size="small" type="danger" text @click="handleDelete(a)">删除</el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 新建形象：上传视频触发生成任务 -->
    <el-dialog v-model="createVisible" title="新建形象" width="620px" :close-on-click-modal="false">
      <el-form label-width="90px">
        <el-form-item label="名称" required>
          <el-input v-model="createForm.name" placeholder="显示名称，如：客服小美" />
        </el-form-item>
        <el-form-item label="形象 ID" required>
          <el-input v-model="createForm.avatar_id" placeholder="唯一标识，仅字母/数字/下划线/短横线">
            <template #append>
              <el-button @click="createForm.avatar_id = generateAvatarId()">随机</el-button>
            </template>
          </el-input>
          <div style="font-size: 12px; color: #909399; line-height: 1.6">
            已自动生成 8 位随机数，可自行修改。生成文件保存在 data/avatars/&lt;形象 ID&gt;/
          </div>
        </el-form-item>
        <el-form-item label="模型类型" required>
          <!-- 选项显示用可读名称，提交给后端的是 value（真实模型名） -->
          <el-select v-model="createForm.model_type" style="width: 100%">
            <el-option
              v-for="m in MODEL_OPTIONS"
              :key="m.value"
              :label="optionDisplayLabel(m)"
              :value="m.value"
            >
              <span class="model-option">
                <span>{{ m.label }}</span>
                <el-tag v-if="m.commercial" size="small" type="warning" effect="plain">
                  商用版
                </el-tag>
              </span>
            </el-option>
          </el-select>
          <div class="form-hint">{{ COMMERCIAL_HINT }}</div>
        </el-form-item>
        <!-- ultralight 专用参数 -->
        <template v-if="createForm.model_type === 'ultralight'">
          <el-form-item label="模型权重">
            <div style="width: 100%">
              <el-upload
                ref="checkpointUploadRef"
                :auto-upload="false"
                :limit="1"
                accept=".pth,.pt,.bin"
                :on-change="onCheckpointChange"
                :on-remove="onCheckpointRemove"
                :on-exceed="onCheckpointExceed"
              >
                <el-button>
                  <el-icon><UploadFilled /></el-icon> 选择 checkpoint 文件
                </el-button>
                <template #tip>
                  <div class="el-upload__tip">
                    模型权重（.pth）
                  </div>
                </template>
              </el-upload>
            </div>
          </el-form-item>
          <el-form-item label="闭嘴模式">
            <el-switch v-model="createForm.is_silence" />
            <span style="margin-left: 8px; font-size: 12px; color: #909399">
              {{
                createForm.is_silence
                  ? '视频已是闭嘴帧，直接生成'
                  : '视频有人说话，先用模型转成闭嘴帧'
              }}
            </span>
          </el-form-item>
        </template>
        <el-form-item label="形象视频" required>
          <div style="width: 100%">
            <el-upload
              ref="uploadRef"
              :auto-upload="false"
              :limit="1"
              accept="video/*"
              :on-change="onFileChange"
              :on-remove="onFileRemove"
              :on-exceed="onFileExceed"
            >
              <el-button>
                <el-icon><UploadFilled /></el-icon> 选择视频文件
              </el-button>
              <template #tip>
                <div class="el-upload__tip">
                  建议：单人正面、口型清晰、闭嘴不说话的视频
                </div>
              </template>
            </el-upload>
          </div>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="createForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">提交生成</el-button>
      </template>
    </el-dialog>

    <!-- 编辑形象元数据 -->
    <el-dialog v-model="editVisible" title="编辑形象" width="520px">
      <el-form label-width="90px">
        <el-form-item label="形象 ID">
          <el-input :model-value="editForm.avatar_id" disabled />
        </el-form-item>
        <el-form-item label="名称">
          <el-input v-model="editForm.name" />
        </el-form-item>
        <el-form-item label="模型类型">
          <el-select v-model="editForm.model_type" style="width: 100%">
            <el-option
              v-for="m in MODEL_OPTIONS"
              :key="m.value"
              :label="optionDisplayLabel(m)"
              :value="m.value"
            >
              <span class="model-option">
                <span>{{ m.label }}</span>
                <el-tag v-if="m.commercial" size="small" type="warning" effect="plain">
                  商用版
                </el-tag>
              </span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="editForm.description" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onActivated, onUnmounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, genFileId } from 'element-plus'
import type { UploadFile, UploadInstance, UploadRawFile } from 'element-plus'
import { Picture, Plus, Refresh, UploadFilled } from '@element-plus/icons-vue'
import PageTitle from '@/components/layout/PageTitle.vue'
import { useAvatarsStore } from '@/stores/avatars'
import { useLivestreamStore } from '@/stores/livestream'
import {
  avatarThumbnailUrl,
  createAvatar,
  createAvatarTask,
  deleteAvatar,
  getAvatarTask,
  listAvatarTasks,
  updateAvatar,
} from '@/api/admin'
import type { AdminAvatar, AvatarTask } from '@/types'

const router = useRouter()
const store = useAvatarsStore()
const livestream = useLivestreamStore()

interface ModelOption {
  value: string
  label: string
  /** 仅商用版 LiveTalking 支持 */
  commercial?: boolean
}

/**
 * 模型类型选项：label 用于界面展示，value 是发给后端的真实模型名。
 * 其余模型（dinet）暂未开放。
 */
const MODEL_OPTIONS: ModelOption[] = [
  { value: 'ultralight', label: '高精度单人模型', commercial: true },
  { value: 'wav2lipls', label: 'Wav2Lipls', commercial: true },
  { value: 'wav2lip', label: 'Wav2Lip' },
  { value: 'musetalk', label: 'MuseTalk' },
]

const COMMERCIAL_HINT =
  '标注「商用版」的模型仅商用版 LiveTalking 支持；Wav2Lip / MuseTalk 开源版可用。'

/** 下拉收起后的显示文案；展开时由 el-option 默认插槽渲染名称+标签，避免重复 */
function optionDisplayLabel(m: ModelOption): string {
  return m.commercial ? `${m.label}（商用版）` : m.label
}
/** 轮询间隔，与 LiveTalking 生成页保持一致 */
const POLL_INTERVAL = 5000
/** 连续请求失败多少次后放弃轮询（任务可能已随服务重启消失） */
const MAX_POLL_FAILURES = 12

const uploadRef = ref<UploadInstance>()
const videoFile = ref<File | null>(null)

// ultralight 专用：是否已是闭嘴视频 + 可选上传的视觉模型权重
const checkpointUploadRef = ref<UploadInstance>()
const checkpointFile = ref<File | null>(null)

const createVisible = ref(false)
const creating = ref(false)
const createForm = reactive({
  name: '',
  avatar_id: '',
  model_type: 'wav2lipls',
  img_size: 192,
  is_silence: true,
  description: '',
})

const editVisible = ref(false)
const saving = ref(false)
const editForm = reactive({ avatar_id: '', name: '', model_type: '', description: '' })

/** 生成中形象的进度，key 为 avatar_id */
const progress = ref<Record<string, number>>({})

// ── 状态展示 ────────────────────────────────────────────────

const STATUS_LABELS: Record<string, string> = {
  pending: '生成中',
  running: '生成中',
  completed: '已完成',
  failed: '生成失败',
  '': '未生成',
}

function statusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status
}

/** 卡片上展示的模型名：已知模型用可读名称，未知模型原样显示 */
function modelLabel(modelType: string): string {
  return MODEL_OPTIONS.find((m) => m.value === modelType)?.label ?? modelType
}

/** 该模型是否需要商用版 LiveTalking（仅用于界面标注，不影响提交） */
function isCommercialModel(modelType: string): boolean {
  return MODEL_OPTIONS.find((m) => m.value === modelType)?.commercial === true
}

function statusPill(status: string): string {
  if (status === 'completed') return 'live'
  if (status === 'pending' || status === 'running') return 'scheduled'
  if (status === 'failed') return 'danger'
  return 'draft'
}

/** 生成中的形象不能启动会话 */
function canUse(a: AdminAvatar): boolean {
  return a.status !== 'pending' && a.status !== 'running'
}

/** 点「刷新」时递增，强制所有缩略图重取 */
const thumbVersion = ref(0)

/**
 * 缩略图地址。
 *
 * el-image 只在 src 字符串变化时才重新加载，而生成期间缩略图还不存在（404），
 * 错误态会一直保留——生成完成后列表虽然刷新了，但地址没变，图片不会重取。
 * 因此把状态和刷新计数带进查询参数：任一项变化都会让 URL 变化，从而触发重载。
 */
function thumbUrl(a: AdminAvatar): string {
  const base = avatarThumbnailUrl(livestream.ltBaseUrl, a.avatar_id)
  return `${base}?v=${a.status || 'none'}-${thumbVersion.value}`
}

// ── 列表加载 ────────────────────────────────────────────────

// 视图被 keep-alive 缓存，用 onActivated 而非 onMounted：
// 每次切回来都重读 LiveTalking 地址并刷新列表，设置页改地址后无需刷新整页
onActivated(async () => {
  await livestream.fetchLtBaseUrl()
  await reload()
  await resumePendingPolls()
})

/** force=true 时连缩略图一起重取（手动刷新、生成结束后回写失败等场景） */
async function reload(force = false) {
  if (force) thumbVersion.value++
  try {
    await store.fetchAll()
  } catch (err: any) {
    ElMessage.error(err.message || '加载形象列表失败')
  }
}

// ── 生成任务轮询 ────────────────────────────────────────────

const pollTimers = new Map<string, number>()
const pollFailures = new Map<string, number>()

function stopPoll(taskId: string) {
  const timer = pollTimers.get(taskId)
  if (timer !== undefined) {
    window.clearInterval(timer)
    pollTimers.delete(taskId)
  }
  pollFailures.delete(taskId)
}

async function pollOnce(taskId: string, avatarId: string) {
  let task: AvatarTask | null
  try {
    task = await getAvatarTask(livestream.ltBaseUrl, taskId)
  } catch {
    // 网络抖动，稍后重试
    const failures = (pollFailures.get(taskId) || 0) + 1
    pollFailures.set(taskId, failures)
    if (failures >= MAX_POLL_FAILURES) stopPoll(taskId)
    return
  }
  pollFailures.delete(taskId)

  if (!task) {
    // 任务已被清理，无法再得知结果
    stopPoll(taskId)
    delete progress.value[avatarId]
    return
  }

  progress.value[avatarId] = task.progress
  if (task.status !== 'completed' && task.status !== 'failed') return

  stopPoll(taskId)
  delete progress.value[avatarId]
  try {
    await updateAvatar(livestream.ltBaseUrl, avatarId, { status: task.status })
    // 缩略图此时才生成出来，force 一次确保图片真的重取，而不只是列表数字变了
    await reload(true)
    if (task.status === 'completed') {
      ElMessage.success(`形象 ${avatarId} 生成完成`)
    } else {
      ElMessage.error(`形象 ${avatarId} 生成失败：${task.error_msg || '未知错误'}`)
    }
  } catch {
    // 状态回写失败：刷新后仍是 pending，会由 resumePendingPolls 重新接上
  }
}

function startPoll(taskId: string, avatarId: string) {
  if (pollTimers.has(taskId)) return
  pollTimers.set(taskId, window.setInterval(() => pollOnce(taskId, avatarId), POLL_INTERVAL))
  pollOnce(taskId, avatarId)
}

/** 刷新页面后，为仍处于生成中的形象找回任务继续轮询 */
async function resumePendingPolls() {
  const pending = store.avatars.filter((a) => a.status === 'pending' || a.status === 'running')
  if (!pending.length) return
  try {
    const tasks = await listAvatarTasks(livestream.ltBaseUrl)
    for (const a of pending) {
      const task = tasks.find(
        (t) => t.avatar_id === a.avatar_id && (t.status === 'pending' || t.status === 'running')
      )
      if (task) startPoll(task.task_id, a.avatar_id)
    }
  } catch {
    // 无法恢复轮询不影响列表展示
  }
}

onUnmounted(() => {
  for (const taskId of [...pollTimers.keys()]) stopPoll(taskId)
})

// ── 新建形象 ────────────────────────────────────────────────

/** 预生成 8 位随机数字 ID，并避开当前列表里已有的形象 */
function generateAvatarId(): string {
  const existing = new Set(store.avatars.map((a) => a.avatar_id))
  let id = ''
  do {
    id = String(Math.floor(Math.random() * 1e8)).padStart(8, '0')
  } while (existing.has(id))
  return id
}

function openCreate() {
  createForm.name = ''
  createForm.avatar_id = generateAvatarId()
  createForm.model_type = 'ultralight'
  createForm.img_size = 152
  createForm.is_silence = true
  createForm.description = ''
  videoFile.value = null
  checkpointFile.value = null
  uploadRef.value?.clearFiles()
  checkpointUploadRef.value?.clearFiles()
  createVisible.value = true
}

function onFileChange(file: UploadFile) {
  videoFile.value = (file.raw as File) || null
}

function onFileRemove() {
  videoFile.value = null
}

/** 只允许一个文件：再选时替换掉旧的 */
function onFileExceed(files: File[]) {
  uploadRef.value?.clearFiles()
  const file = files[0] as UploadRawFile
  file.uid = genFileId()
  uploadRef.value?.handleStart(file)
}

function onCheckpointChange(file: UploadFile) {
  checkpointFile.value = (file.raw as File) || null
}

function onCheckpointRemove() {
  checkpointFile.value = null
}

function onCheckpointExceed(files: File[]) {
  checkpointUploadRef.value?.clearFiles()
  const file = files[0] as UploadRawFile
  file.uid = genFileId()
  checkpointUploadRef.value?.handleStart(file)
}

/** 生成尺寸由模型决定，不暴露给用户修改：wav2lipls 用 192，ultralight 用 152，其余用 256 */
watch(
  () => createForm.model_type,
  (modelType) => {
    createForm.img_size = modelType === 'wav2lipls' ? 192 : modelType === 'ultralight' ? 152 : 256
    // 切走 ultralight 时清空权重文件，避免误带
    if (modelType !== 'ultralight') {
      checkpointFile.value = null
      checkpointUploadRef.value?.clearFiles()
    }
  }
)

async function submitCreate() {
  const avatarId = createForm.avatar_id.trim()
  if (!createForm.name.trim()) return ElMessage.warning('请填写名称')
  if (!avatarId) return ElMessage.warning('请填写形象 ID')
  if (!/^[A-Za-z0-9_-]+$/.test(avatarId)) {
    return ElMessage.warning('形象 ID 只能包含字母、数字、下划线和短横线')
  }
  if (!videoFile.value) return ElMessage.warning('请上传形象视频')

  creating.value = true
  try {
    const form = new FormData()
    form.append('model', createForm.model_type)
    form.append('avatar_id', avatarId)
    form.append('img_size', String(createForm.img_size))
    if (createForm.model_type === 'ultralight') {
      form.append('is_silence', String(createForm.is_silence))
      if (checkpointFile.value) form.append('checkpoint_file', checkpointFile.value)
    }
    form.append('video_file', videoFile.value)

    const taskId = await createAvatarTask(livestream.ltBaseUrl, form)
    // 元数据先落库（pending），任务结束后再回写最终状态
    await createAvatar(livestream.ltBaseUrl, {
      avatar_id: avatarId,
      name: createForm.name.trim(),
      description: createForm.description,
      model_type: createForm.model_type,
      status: 'pending',
    })

    createVisible.value = false
    await store.fetchAll()
    startPoll(taskId, avatarId)
    ElMessage.success('已提交生成任务，可关闭页面，稍后回来查看进度')
  } catch (err: any) {
    ElMessage.error(err.message || '创建失败')
  } finally {
    creating.value = false
  }
}

// ── 编辑 / 删除 / 使用 ──────────────────────────────────────

function openEdit(a: AdminAvatar) {
  editForm.avatar_id = a.avatar_id
  editForm.name = a.name
  editForm.model_type = a.model_type
  editForm.description = a.description
  editVisible.value = true
}

async function submitEdit() {
  saving.value = true
  try {
    await updateAvatar(livestream.ltBaseUrl, editForm.avatar_id, {
      name: editForm.name,
      model_type: editForm.model_type,
      description: editForm.description,
    })
    editVisible.value = false
    ElMessage.success('已保存')
    await store.fetchAll()
  } catch (err: any) {
    ElMessage.error(err.message || '保存失败')
  } finally {
    saving.value = false
  }
}

async function handleDelete(a: AdminAvatar) {
  try {
    await ElMessageBox.confirm(
      `将删除形象「${a.name || a.avatar_id}」及其全部生成数据（data/avatars/${a.avatar_id}/），操作不可恢复。`,
      '删除形象',
      { type: 'warning' }
    )
  } catch {
    return // 用户取消
  }
  try {
    await deleteAvatar(livestream.ltBaseUrl, a.avatar_id)
    ElMessage.success('已删除')
    await store.fetchAll()
  } catch (err: any) {
    ElMessage.error(err.message || '删除失败')
  }
}

/** 跳转直播控制台并预选该形象 */
function handleUse(a: AdminAvatar) {
  router.push({
    path: '/',
    query: { avatar: a.avatar_id, ...(a.model_type ? { model: a.model_type } : {}) },
  })
}
</script>

<style scoped>
.list-meta {
  margin: 0 0 14px;
  font-size: 11px;
  color: var(--muted);
}

.avatar-card__thumb {
  display: block;
  width: 100%;
  aspect-ratio: 1 / 1;
  background: #f5f7fa;
}

.avatar-card__ph {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  aspect-ratio: 1 / 1;
  color: #c2cad9;
  background: #f5f7fa;
}

.avatar-card__body {
  padding: 12px;
}

.avatar-card__title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.avatar-card__name {
  font-size: 13px;
  font-weight: 650;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.avatar-card__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
  font-size: 11px;
  color: var(--muted);
}

/* 模型下拉选项：名称 + 商用版角标 */
.model-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

/* 模型类型下方的说明，独占一行 */
.form-hint {
  width: 100%;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.6;
  color: #909399;
}
.avatar-card__meta code {
  font-size: 10px;
  color: var(--muted);
}

.avatar-card__desc {
  margin-top: 8px;
  font-size: 11px;
  line-height: 1.6;
  color: #55617a;
  min-height: 35px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.avatar-card__desc--empty {
  color: #b6bfcc;
}

.avatar-card__actions {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 8px 12px;
  border-top: 1px solid var(--line);
}

.avatar-card__actions .el-button + .el-button {
  margin-left: 0;
}

.avatar-card__actions .el-button--danger {
  margin-left: auto;
}
</style>
