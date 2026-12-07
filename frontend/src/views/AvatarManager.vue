<template>
  <div>
    <PageTitle
      eyebrow="DIGITAL HUMAN"
      title="形象管理"
      description="上传形象视频生成数字人。生成任务在 LiveTalking 引擎侧执行，可离开页面稍后回来查看进度。"
    >
      <template #actions>
        <el-button :loading="store.loading" @click="reload()">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon> 新建形象
        </el-button>
      </template>
    </PageTitle>

    <p class="list-meta">
      数据来自 {{ livestream.serviceLabel }}，共 {{ store.avatars.length }} 个形象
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
            已自动生成 8 位随机数，可自行修改。
            <template v-if="livestream.ltMode === 'cloud'">
              云端私有形象会实际保存为「用户ID/形象 ID」，以生成后的列表为准。
            </template>
            <template v-else>生成文件保存在 data/avatars/&lt;形象 ID&gt;/</template>
          </div>
        </el-form-item>
        <el-form-item label="模型类型" required>
          <!-- 选项显示用可读名称，提交给后端的是 value（真实模型名） -->
          <el-select v-model="createForm.model_type" style="width: 100%">
            <el-option
              v-for="m in modelOptions"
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
import { computed, onActivated, onUnmounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, genFileId } from 'element-plus'
import type { UploadFile, UploadInstance, UploadRawFile } from 'element-plus'
import { Picture, Plus, Refresh, UploadFilled } from '@element-plus/icons-vue'
import PageTitle from '@/components/layout/PageTitle.vue'
import { useAvatarsStore } from '@/stores/avatars'
import { useLivestreamStore } from '@/stores/livestream'
import {
  avatarThumbUrl,
  createAvatarWithVideo,
  deleteAvatar,
  getAvatarTask,
  listAvatarTasks,
  updateAvatar,
} from '@/api/lt_service'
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
 * 云服务提供 EchoHead / 高精度单人模型 / Wav2Lipls；本地引擎另外支持 Wav2Lip / MuseTalk。
 * EchoHead 为默认模型。
 */
const MODEL_OPTIONS_LOCAL: ModelOption[] = [
  { value: 'echohead', label: 'EchoHead', commercial: true },
  { value: 'ultralight', label: '高精度单人模型', commercial: true },
  { value: 'wav2lipls', label: 'Wav2Lipls', commercial: true },
  { value: 'wav2lip', label: 'Wav2Lip' },
  { value: 'musetalk', label: 'MuseTalk' },
]

const MODEL_OPTIONS_CLOUD: ModelOption[] = [
  { value: 'echohead', label: 'EchoHead', commercial: true },
  { value: 'ultralight', label: '高精度单人模型', commercial: true },
  { value: 'wav2lipls', label: 'Wav2Lipls', commercial: true },
]

/** 当前模式可选的模型（新建/编辑下拉用） */
const modelOptions = computed(() =>
  livestream.ltMode === 'cloud' ? MODEL_OPTIONS_CLOUD : MODEL_OPTIONS_LOCAL
)

/** 全部模型（展示已存在形象的模型名时用，不受当前模式限制） */
const ALL_MODEL_OPTIONS = [...MODEL_OPTIONS_LOCAL, ...MODEL_OPTIONS_CLOUD]

const COMMERCIAL_HINT = computed(() =>
  livestream.ltMode === 'cloud'
    ? '云服务提供 EchoHead / 高精度单人模型 / Wav2Lipls 三种模型。'
    : '标注「商用版」的模型仅商用版 LiveTalking 支持；Wav2Lip / MuseTalk 开源版可用。'
)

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
  model_type: 'echohead',
  img_size: 256,
  is_silence: true,
  description: '',
})

const editVisible = ref(false)
const saving = ref(false)
const editForm = reactive({ avatar_id: '', name: '', description: '' })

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

/** 卡片上展示的模型名：已知模型用可读名称，未知模型原样显示（跨模式查全部模型） */
function modelLabel(modelType: string): string {
  return ALL_MODEL_OPTIONS.find((m) => m.value === modelType)?.label ?? modelType
}

/** 该模型是否需要商用版 LiveTalking / 云服务（仅用于界面标注，不影响提交） */
function isCommercialModel(modelType: string): boolean {
  return ALL_MODEL_OPTIONS.find((m) => m.value === modelType)?.commercial === true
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

/**
 * 缩略图地址。
 *
 * 本地引擎的缩略图接口地址固定，生成完成后 URL 不变，需要带 updated_at 让
 * el-image 真正重取；云服务返回的是带签名的完整地址（不能追加参数，每次拉
 * 列表都会重新签名）。差异收敛在 avatarThumbUrl 里。
 */
function thumbUrl(a: AdminAvatar): string {
  return avatarThumbUrl(livestream.serviceConfig, a)
}

// ── 列表加载 ────────────────────────────────────────────────

// 视图被 keep-alive 缓存，用 onActivated 而非 onMounted：
// 每次切回来都重读数字人服务配置并刷新列表，设置页改地址后无需刷新整页
onActivated(async () => {
  await livestream.fetchLtConfig()
  await reload()
  await resumePendingPolls()
})

/** force=true 时连缩略图一起重取（手动刷新、生成结束后回写失败等场景） */
async function reload() {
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
    task = await getAvatarTask(livestream.serviceConfig, taskId)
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
    // 最终状态由 LiveTalking 任务线程写入元数据，这里只刷新列表
    await reload()
    if (task.status === 'completed') {
      ElMessage.success(`形象 ${avatarId} 生成完成`)
    } else {
      ElMessage.error(`形象 ${avatarId} 生成失败：${task.error_msg || '未知错误'}`)
    }
  } catch {
    // 刷新失败：稍后手动刷新即可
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
    const tasks = await listAvatarTasks(livestream.serviceConfig, store.avatars)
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
  createForm.model_type = 'echohead'
  createForm.img_size = 256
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
    // 本地与云端都是「一个请求完成元数据落库 + 触发生成任务」，
    // 字段名差异由统一出口 createAvatarWithVideo 处理
    const { taskId, avatarId: createdId } = await createAvatarWithVideo(livestream.serviceConfig, {
      avatarId,
      name: createForm.name.trim(),
      description: createForm.description,
      modelType: createForm.model_type,
      video: videoFile.value,
      isSilence: createForm.is_silence,
      checkpoint: checkpointFile.value,
      imgSize: createForm.img_size,
    })

    createVisible.value = false
    await store.fetchAll()
    // 云端私有形象的 ID 会带「用户ID/」前缀，轮询要用接口返回值
    if (taskId) startPoll(taskId, createdId || avatarId)
    ElMessage.success('已提交生成任务，可关闭页面，稍后回来查看进度')
  } catch (err: any) {
    ElMessage.error(err.message || '创建失败')
  } finally {
    creating.value = false
  }
}

// ── 编辑 / 删除 / 使用 ──────────────────────────────────────

/** 正在编辑的形象（云端更新/删除要用记录 ID，不能用 avatar_id） */
const editingAvatar = ref<AdminAvatar | null>(null)

function openEdit(a: AdminAvatar) {
  editingAvatar.value = a
  editForm.avatar_id = a.avatar_id
  editForm.name = a.name
  editForm.description = a.description
  editVisible.value = true
}

async function submitEdit() {
  if (!editingAvatar.value) return
  saving.value = true
  try {
    await updateAvatar(livestream.serviceConfig, editingAvatar.value, {
      name: editForm.name,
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
      `将删除形象「${a.name || a.avatar_id}」及其全部生成数据，操作不可恢复。`,
      '删除形象',
      { type: 'warning' }
    )
  } catch {
    return // 用户取消
  }
  try {
    await deleteAvatar(livestream.serviceConfig, a)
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
