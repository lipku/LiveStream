<template>
  <div>
    <PageTitle
      eyebrow="LIVE CONTENT"
      title="话术管理"
      description="管理直播话术、音频与视频素材，直播时按队列自动补位播放。"
    >
      <template #actions>
        <el-button type="primary" @click="createVisible = true">
          <el-icon><Plus /></el-icon> 新建话术
        </el-button>
      </template>
    </PageTitle>

    <div class="script-layout">
      <!-- ── 左栏：话术库 ── -->
      <section class="panel script-library">
        <div class="panel-heading">
          <div>
            <h2>我的话术</h2>
            <p>共 {{ store.scripts.length }} 条 · 按{{ playMode === 'sequential' ? '顺序' : '随机' }}补位</p>
          </div>
          <el-button size="small" :loading="store.loading" @click="store.fetchAll()">刷新</el-button>
        </div>

        <!-- 补位播放方式：改动立即生效，下一次自动补位即按新方式取话术 -->
        <div class="library-toolbar">
          <span class="quick-label">补位方式</span>
          <el-radio-group v-model="playMode" size="small" @change="handleModeChange">
            <el-radio-button value="sequential">顺序</el-radio-button>
            <el-radio-button value="random">随机</el-radio-button>
          </el-radio-group>
          <span class="library-tip">顺序模式按列表从上到下循环 · 拖动左侧手柄可调整顺序</span>
        </div>

        <div
          v-loading="store.loading"
          class="library-body"
          @dragover="onBodyDragOver"
          @drop.prevent="onBodyDrop"
          @dragleave="onDragLeave"
        >
          <el-empty
            v-if="!store.loading && !store.scripts.length"
            description="还没有话术，点击右上角新建"
            :image-size="70"
          />
          <div
            v-for="(s, index) in store.scripts"
            :key="s.id"
            class="script-row"
            :class="{
              selected: s.id === selectedId,
              disabled: !s.enabled,
              dragging: s.id === draggingId,
              'drop-before': dropIndex === index,
              'drop-after': index === store.scripts.length - 1 && dropIndex === store.scripts.length,
            }"
            role="button"
            tabindex="0"
            @click="selectedId = s.id"
            @keydown.enter.prevent="selectedId = s.id"
            @dragover="onDragOver($event, index)"
            @drop.prevent="onDrop"
          >
            <span
              class="script-drag"
              draggable="true"
              title="拖动调整顺序"
              @dragstart="onDragStart($event, index)"
              @dragend="onDragEnd"
            >
              <el-icon><Rank /></el-icon>
            </span>
            <span class="script-type" :class="`script-type--${s.type}`">{{ typeLabel(s.type) }}</span>
            <span class="script-main">
              <b>{{ s.title }}</b>
              <small>{{ s.content?.slice(0, 40) || s.file_path || '（无内容）' }}</small>
            </span>
            <span class="script-order" title="播放顺序">#{{ index + 1 }}</span>
            <span class="script-plays">{{ s.play_count }} 次</span>
          </div>
        </div>
      </section>

      <!-- ── 右栏：详情 ── -->
      <section class="panel script-detail">
        <el-empty
          v-if="!selected"
          description="从左侧选择一条话术查看详情"
          :image-size="80"
        />
        <template v-else>
          <div class="panel-heading">
            <div>
              <h2>{{ selected.title }}</h2>
              <p>{{ typeLabel(selected.type) }} · 已播放 {{ selected.play_count }} 次</p>
            </div>
            <div class="detail-actions">
              <span class="detail-toggle-label">
                {{ selected.enabled ? '已启用' : '已停用' }}
              </span>
              <el-switch
                :model-value="selected.enabled"
                size="small"
                @change="handleToggle(selected)"
              />
            </div>
          </div>

          <div class="detail-tags">
            <span class="script-type" :class="`script-type--${selected.type}`">
              {{ typeLabel(selected.type) }}
            </span>
            <span v-for="t in selected.tags" :key="t" class="detail-tag">{{ t }}</span>
          </div>

          <div class="detail-body">
            <p v-if="selected.content" class="detail-text">{{ selected.content }}</p>

            <!-- 音频话术：试听（文件由后端 /api/scripts/{id}/file 提供） -->
            <div v-if="selected.type === 'audio'" class="detail-media">
              <el-button
                :type="playingId === selected.id ? 'warning' : 'primary'"
                :disabled="!selected.file_path"
                @click="handlePlay(selected)"
              >
                <el-icon><component :is="playingId === selected.id ? 'VideoPause' : 'VideoPlay'" /></el-icon>
                {{ playingId === selected.id ? '停止试听' : '试听音频' }}
              </el-button>
              <span v-if="!selected.file_path" class="detail-hint">尚未上传音频文件</span>
            </div>

            <!-- 视频话术与尚未上传文件的文字话术：维持上传 -->
            <div
              v-if="selected.type === 'video' || (selected.type === 'text' && !selected.content)"
              class="detail-media"
            >
              <el-upload
                :show-file-list="false"
                :before-upload="(f: UploadFile) => handleUpload(selected!.id, f)"
                :accept="selected.type === 'video' ? 'video/*' : 'audio/*'"
              >
                <el-button type="primary" plain>
                  <el-icon><Upload /></el-icon>
                  {{ selected.type === 'video' ? '上传视频文件' : '上传音频文件' }}
                </el-button>
              </el-upload>
              <span v-if="selected.file_path" class="detail-hint">已有文件：{{ selected.file_path }}</span>
            </div>
          </div>

          <div class="detail-foot">
            <el-button type="danger" plain @click="handleDelete(selected.id)">
              <el-icon><Delete /></el-icon> 删除话术
            </el-button>
          </div>
        </template>
      </section>
    </div>

    <!-- 新建话术 -->
    <el-dialog v-model="createVisible" title="新建话术" width="560px" destroy-on-close>
      <ScriptForm @created="onCreated" />
    </el-dialog>

    <!-- 试听用的音频元素，全列表共用一个 -->
    <audio ref="audioEl" @ended="playingId = null" @error="onPlayError" />
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, onDeactivated, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { Rank } from '@element-plus/icons-vue'
import { useScriptsStore } from '@/stores/scripts'
import {
  deleteScript,
  reorderScripts,
  scriptFileUrl,
  toggleScript,
  uploadFile,
} from '@/api/scripts'
import { getSettings, updateSettings } from '@/api/settings'
import type { Script } from '@/types'
import PageTitle from '@/components/layout/PageTitle.vue'
import ScriptForm from '@/components/scripts/ScriptForm.vue'

const store = useScriptsStore()

const createVisible = ref(false)
const audioEl = ref<HTMLAudioElement>()
/** 正在试听的话术 id，null 表示没有在播 */
const playingId = ref<number | null>(null)
/** 列表中选中的话术 id */
const selectedId = ref<number | null>(null)

/** 补位播放方式：下次自动补位时后端按此取话术 */
const playMode = ref<'sequential' | 'random'>('random')

const selected = computed(() => store.scripts.find((s) => s.id === selectedId.value) ?? null)

// 列表变化后（新建/删除/刷新）保证选中项仍然有效
watch(
  () => store.scripts,
  (list) => {
    if (!list.some((s) => s.id === selectedId.value)) {
      selectedId.value = list[0]?.id ?? null
    }
  },
  { immediate: true }
)

// 视图被 keep-alive 缓存，用 onActivated 让列表和地址保持一致
onActivated(() => {
  store.fetchAll()
  loadPlayMode()
})
// 切走时停掉试听，避免在后台继续响
onDeactivated(stopPlay)

const TYPE_LABELS: Record<string, string> = { text: '文字', audio: '音频', video: '视频' }
function typeLabel(t: string): string { return TYPE_LABELS[t] || t }

async function loadPlayMode() {
  try {
    const settings = await getSettings()
    playMode.value = settings.script_play_mode === 'sequential' ? 'sequential' : 'random'
  } catch {
    // 读设置失败不影响话术列表，保持当前值
  }
}

async function handleModeChange(value: string | number | boolean | undefined) {
  const mode = value === 'sequential' ? 'sequential' : 'random'
  try {
    await updateSettings({ script_play_mode: mode })
  } catch {
    // 保存失败：回滚选中值，避免界面显示与实际播放方式不一致
    playMode.value = mode === 'sequential' ? 'random' : 'sequential'
  }
}

/** 把当前列表顺序提交给后端 */
async function persistOrder() {
  try {
    await reorderScripts(store.scripts.map((s) => s.id))
  } catch {
    // 保存失败就回到服务端顺序，避免界面顺序与实际播放顺序不一致
    await store.fetchAll()
  }
}

// ── 拖动排序 ──
/** 正在拖动的话术 id，null 表示没有在拖 */
const draggingId = ref<number | null>(null)
/** 落点边界下标（0..length），拖动时据此显示插入线 */
const dropIndex = ref<number | null>(null)

function onDragStart(event: DragEvent, index: number) {
  const script = store.scripts[index]
  if (!script) return
  draggingId.value = script.id
  dropIndex.value = index

  const dt = event.dataTransfer
  if (!dt) return
  dt.effectAllowed = 'move'
  // 某些浏览器不设置数据就不允许拖动
  dt.setData('text/plain', String(script.id))
  // 手柄很小，用整行做拖动影像更直观
  const row = (event.currentTarget as HTMLElement).closest('.script-row')
  if (row) dt.setDragImage(row, 16, 16)
}

function onDragOver(event: DragEvent, index: number) {
  if (draggingId.value === null) return
  event.preventDefault() // 不阻止默认行为就无法 drop
  const dt = event.dataTransfer
  if (dt) dt.dropEffect = 'move'
  // 以行中线为界，决定落在该行之前还是之后
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  dropIndex.value = event.clientY > rect.top + rect.height / 2 ? index + 1 : index
}

/** 指针落在列表空白处（最后一行下方）时，落点算作列表末尾 */
function onBodyDragOver(event: DragEvent) {
  if (draggingId.value === null) return
  if (event.target !== event.currentTarget) return
  event.preventDefault()
  dropIndex.value = store.scripts.length
}

function onBodyDrop(event: DragEvent) {
  if (event.target !== event.currentTarget) return // 行内的 drop 已经处理过
  event.preventDefault()
  if (dropIndex.value === null) dropIndex.value = store.scripts.length
  onDrop()
}

async function onDrop() {
  const insertAt = dropIndex.value
  const dragging = draggingId.value
  onDragEnd()
  if (insertAt === null || dragging === null) return

  const from = store.scripts.findIndex((s) => s.id === dragging)
  if (from < 0) return
  // insertAt 是在移除前的列表坐标里算的，移除前面的项后边界要左移一位
  const target = from < insertAt ? insertAt - 1 : insertAt
  if (target === from) return

  const [moved] = store.scripts.splice(from, 1)
  store.scripts.splice(target, 0, moved)
  await persistOrder()
}

function onDragEnd() {
  draggingId.value = null
  dropIndex.value = null
}

/** 拖出列表范围时收起插入线 */
function onDragLeave(event: DragEvent) {
  if (draggingId.value === null) return
  const related = event.relatedTarget as Node | null
  if (!related || !(event.currentTarget as HTMLElement).contains(related)) {
    dropIndex.value = null
  }
}

async function onCreated() {
  createVisible.value = false
  await store.fetchAll()
}

async function handleToggle(row: Script) {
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

<style scoped>
.script-layout {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

.script-library,
.script-detail {
  padding: 18px;
}

/* 补位方式切换行 */
.library-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}
.library-tip {
  font-size: 10px;
  color: var(--muted);
}

.library-body {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: calc(100vh - 260px);
  overflow-y: auto;
  min-height: 160px;
}

/* ── 列表行 ── */
.script-row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 11px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
  text-align: left;
  cursor: pointer;
  font: inherit;
  transition: border-color 0.12s, background 0.12s;
}
.script-row:hover {
  border-color: var(--el-color-primary-light-7);
  background: #fafbff;
}
.script-row.selected {
  border-color: var(--el-color-primary-light-5);
  background: var(--blue-soft);
}
/* 停用的话术整体降饱和，和启用状态一眼可分 */
.script-row.disabled {
  opacity: 0.55;
}

.script-type {
  flex: none;
  padding: 2px 7px;
  border-radius: 5px;
  font-size: 10px;
  font-weight: 600;
  background: var(--slate-soft);
  color: #55617a;
}
.script-type--audio {
  background: var(--amber-soft);
  color: var(--amber);
}
.script-type--video {
  background: var(--red-soft);
  color: var(--red);
}

.script-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.script-main b {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.script-main small {
  font-size: 11px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 当前播放顺序（顺序模式下从上到下循环） */
.script-order {
  flex: none;
  min-width: 16px;
  text-align: center;
  font-size: 10px;
  font-variant-numeric: tabular-nums;
  color: var(--muted);
}

.script-plays {
  flex: none;
  font-size: 10px;
  color: var(--muted);
}

/* 拖动排序手柄 */
.script-drag {
  flex: none;
  display: flex;
  align-items: center;
  margin-left: -4px;
  padding: 2px 1px;
  color: var(--muted);
  cursor: grab;
}
.script-drag:hover {
  color: var(--el-color-primary);
}
.script-drag:active {
  cursor: grabbing;
}
.script-drag .el-icon {
  font-size: 14px;
}

/* 拖动中的行淡出，明确正在移动哪一条 */
.script-row.dragging {
  opacity: 0.45;
}

/* 插入位置：用内阴影画线，不占布局、拖动时行不会跳动 */
.script-row.drop-before {
  box-shadow: inset 0 2px 0 var(--el-color-primary);
}
.script-row.drop-after {
  box-shadow: inset 0 -2px 0 var(--el-color-primary);
}

/* ── 详情 ── */
.detail-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.detail-toggle-label {
  font-size: 11px;
  color: var(--muted);
}

.detail-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 12px;
}
.detail-tag {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--blue-soft);
  color: var(--blue-ink);
  font-size: 10px;
  font-weight: 600;
}

.detail-body {
  min-height: 80px;
}

.detail-text {
  margin: 0;
  padding: 14px 16px;
  border-radius: var(--radius-md);
  background: #f8fafd;
  font-size: 12px;
  line-height: 1.85;
  color: #3a465e;
  white-space: pre-wrap;
  word-break: break-word;
}

.detail-media {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
}

.detail-hint {
  font-size: 11px;
  color: var(--muted);
}

.detail-foot {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

@media (max-width: 1280px) {
  .script-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .library-body {
    max-height: 320px;
  }
}
</style>
