<template>
  <div>
    <PageTitle
      eyebrow="MOTION ORCHESTRATION"
      title="动作编排"
      description="直播中会自适应切换动作。"
    >
      <template #actions>
        <el-tag type="warning" effect="plain" size="small">商用版</el-tag>
        <el-button :loading="store.loading" @click="reload()">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon> 新建编排
        </el-button>
      </template>
    </PageTitle>

    <!-- 实时切换形象属于数字人服务的商用能力：云服务与商用版本地引擎都提供 -->
    <!-- <el-alert type="warning" :closable="false" show-icon style="margin-bottom: 12px">
      <template #title>动作编排依赖数字人服务的实时切换形象能力</template>
      <template #default>
        {{ isCloud ? '云服务已提供该接口，编排保存在云端账号下。' : '本地引擎需为商用版；开源版本未提供该接口时，列表加载会提示 404。' }}
        会话中可切换的形象在开播时随 WebRTC 参数下发给服务端。
      </template>
    </el-alert> -->

    <p class="list-meta">共 {{ store.actions.length }} 条动作编排 · 数据来自 {{ livestream.serviceLabel }}</p>

    <el-empty
      v-if="!store.loading && !store.actions.length"
      description="还没有动作编排，点击「新建编排」选择待机形象与可切换形象"
    />

    <el-row :gutter="16">
      <el-col
        v-for="a in store.actions"
        :key="a.id"
        :xs="24"
        :sm="12"
        :md="8"
        :lg="6"
        style="margin-bottom: 16px"
      >
        <el-card class="action-card" :body-style="{ padding: '0' }">
          <el-image
            class="action-card__thumb"
            :src="thumbUrl(a.avatar_id)"
            fit="cover"
            lazy
          >
            <template #placeholder>
              <div class="action-card__ph"><el-icon :size="28"><Picture /></el-icon></div>
            </template>
            <template #error>
              <div class="action-card__ph"><el-icon :size="28"><Picture /></el-icon></div>
            </template>
          </el-image>

          <div class="action-card__body">
            <div class="action-card__title">
              <span class="action-card__name">{{ a.name }}</span>
              <el-tag size="small" type="info" effect="plain">
                {{ a.multiavatar_config.length }} 个可切换
              </el-tag>
            </div>
            <div class="action-card__meta">
              待机形象
              <code>{{ a.avatar_id }}</code>
              <span v-if="avatarsStore.nameOf(a.avatar_id)" style="color: #909399">
                {{ avatarsStore.nameOf(a.avatar_id) }}
              </span>
            </div>

            <div class="action-card__chips">
              <template v-if="a.multiavatar_config.length">
                <el-tag
                  v-for="item in a.multiavatar_config"
                  :key="item.avatarid"
                  size="small"
                  effect="plain"
                >
                  {{ item.avatarid }}
                </el-tag>
              </template>
              <span v-else style="font-size: 12px; color: #c0c4cc">未配置可切换形象</span>
            </div>

            <div v-if="a.description" class="action-card__desc">{{ a.description }}</div>
          </div>

          <div class="action-card__actions">
            <el-button size="small" type="primary" @click="handleUse(a)">使用</el-button>
            <el-button size="small" @click="openView(a)">查看</el-button>
            <el-button size="small" @click="openEdit(a)">编辑</el-button>
            <el-button size="small" type="danger" text @click="handleDelete(a)">删除</el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 新建 / 编辑 -->
    <el-dialog
      v-model="formVisible"
      :title="editingId === null ? '新建动作编排' : '编辑动作编排'"
      width="640px"
      :close-on-click-modal="false"
    >
      <el-form label-width="90px">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" placeholder="如：客服多动作" />
        </el-form-item>
        <el-form-item label="待机形象" required>
          <el-select
            v-model="form.avatar_id"
            style="width: 100%"
            placeholder="启动会话时使用的形象"
            @change="onPrimaryChange"
          >
            <el-option
              v-for="a in avatarsStore.avatars"
              :key="a.avatar_id"
              :label="a.name ? `${a.name}（${a.avatar_id}）` : a.avatar_id"
              :value="a.avatar_id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="切换动作">
          <div style="width: 100%">
            <el-row
              v-for="(row, index) in form.rows"
              :key="index"
              :gutter="8"
              align="middle"
              style="margin-bottom: 8px"
            >
              <el-col :span="11">
                <el-select v-model="row.avatarid" style="width: 100%" placeholder="形象">
                  <el-option
                    v-for="a in optionsFor(row.avatarid)"
                    :key="a.avatar_id"
                    :label="a.name ? `${a.name}（${a.avatar_id}）` : a.avatar_id"
                    :value="a.avatar_id"
                  />
                </el-select>
              </el-col>
              <el-col :span="10">
                <el-input v-model="row.desc" placeholder="说明" />
              </el-col>
              <el-col :span="3">
                <el-button text type="danger" @click="form.rows.splice(index, 1)">删除</el-button>
              </el-col>
            </el-row>
            <el-button size="small" @click="form.rows.push({ avatarid: '', desc: '' })">
              <el-icon><Plus /></el-icon> 添加可切换动作
            </el-button>
            <div style="font-size: 12px; color: #909399; margin-top: 6px; line-height: 1.6">
              会话中可通过切换指令在这些动作之间实时切换；可切换形象的模型类型必须与待机形象一致。
            </div>
          </div>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 查看 -->
    <el-dialog v-model="viewVisible" :title="viewing?.name || '动作编排'" width="560px">
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="名称">{{ viewing?.name }}</el-descriptions-item>
        <el-descriptions-item label="待机形象">
          {{ viewing?.avatar_id }}
          <span v-if="viewing && avatarsStore.nameOf(viewing.avatar_id)" style="color: #909399">
            （{{ avatarsStore.nameOf(viewing.avatar_id) }}）
          </span>
        </el-descriptions-item>
        <el-descriptions-item label="描述">{{ viewing?.description || '-' }}</el-descriptions-item>
        <el-descriptions-item label="更新时间">{{ viewing?.updated_at || '-' }}</el-descriptions-item>
      </el-descriptions>

      <div style="margin: 16px 0 8px; font-size: 13px; color: #606266">实时切换形象</div>
      <el-table :data="viewing?.multiavatar_config || []" size="small" border>
        <el-table-column prop="avatarid" label="形象 ID" min-width="140" />
        <el-table-column label="名称" min-width="120">
          <template #default="{ row }">{{ avatarsStore.nameOf(row.avatarid) || '-' }}</template>
        </el-table-column>
        <el-table-column prop="desc" label="说明" min-width="120" />
      </el-table>
      <template #footer>
        <el-button @click="viewVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Picture, Plus, Refresh } from '@element-plus/icons-vue'
import PageTitle from '@/components/layout/PageTitle.vue'
import { useMultiavatarStore } from '@/stores/multiavatar'
import { useAvatarsStore } from '@/stores/avatars'
import { useLivestreamStore } from '@/stores/livestream'
import { avatarThumbUrl, deleteAction, saveAction } from '@/api/lt_service'
import type { AdminAvatar, MultiavatarAction, MultiavatarItem } from '@/types'

const router = useRouter()
const store = useMultiavatarStore()
const avatarsStore = useAvatarsStore()
const livestream = useLivestreamStore()

const formVisible = ref(false)
const saving = ref(false)
/** null 表示新建 */
const editingId = ref<number | null>(null)
/** 正在编辑的编排（云端更新要带 ID，编辑时也要回传原动作素材配置） */
const editingAction = ref<MultiavatarAction | null>(null)
const form = reactive({
  name: '',
  avatar_id: '',
  description: '',
  rows: [] as MultiavatarItem[],
})

const viewVisible = ref(false)
const viewing = ref<MultiavatarAction | null>(null)

/** 是否云服务模式（决定部分文案与提示） */
const isCloud = computed(() => livestream.ltMode === 'cloud')

// 视图被 keep-alive 缓存，用 onActivated 而非 onMounted：
// 每次切回来都重读数字人服务配置并刷新列表，设置页改地址后无需刷新整页
onActivated(async () => {
  await livestream.fetchLtConfig()
  await Promise.all([reload(), loadAvatars()])
})

/** force 参数保留兼容：缩略图随形象列表以 data URI 返回，刷新即有更新 */
async function reload() {
  try {
    await store.fetchAll()
  } catch (err: any) {
    ElMessage.error(err.message || '加载动作编排失败')
  }
}

async function loadAvatars() {
  try {
    await avatarsStore.fetchAll()
  } catch (err: any) {
    ElMessage.error(err.message || '加载形象列表失败')
  }
}

/** 缩略图地址：本地带 updated_at 版本参数，云端用签名地址原样 */
function thumbUrl(avatarId: string): string {
  const a = avatarsStore.avatars.find((x) => x.avatar_id === avatarId)
  return a ? avatarThumbUrl(livestream.serviceConfig, a) : ''
}

/** 形象 model_type；查不到时为空字符串 */
function avatarModel(avatarId: string): string {
  return avatarsStore.avatars.find((a) => a.avatar_id === avatarId)?.model_type || ''
}

/** 附加形象必须与待机形象同模型；信息缺失时不拦截 */
function modelsMatch(primaryId: string, otherId: string): boolean {
  const primaryModel = avatarModel(primaryId)
  const otherModel = avatarModel(otherId)
  if (!primaryModel || !otherModel) return true
  return primaryModel === otherModel
}

/** 可选形象：排除待机形象且模型类型一致；已选的保留，避免下拉显示为空 */
function optionsFor(current: string): AdminAvatar[] {
  const primaryModel = avatarModel(form.avatar_id)
  return avatarsStore.avatars.filter(
    (a) =>
      a.avatar_id !== form.avatar_id &&
      (a.avatar_id === current || !primaryModel || (a.model_type || '') === primaryModel)
  )
}

/** 待机形象变化后，丢弃待机形象本身与模型不一致的附加行 */
function onPrimaryChange() {
  form.rows = form.rows.filter(
    (r) => !r.avatarid || (r.avatarid !== form.avatar_id && modelsMatch(form.avatar_id, r.avatarid))
  )
}

/** 丢弃未选形象的空行 */
function normalizedRows(): MultiavatarItem[] {
  return form.rows
    .filter((r) => r.avatarid)
    .map((r) => ({ avatarid: r.avatarid, desc: r.desc || '' }))
}

// ── 新建 / 编辑 ─────────────────────────────────────────────

function openCreate() {
  editingId.value = null
  editingAction.value = null
  form.name = ''
  form.avatar_id = ''
  form.description = ''
  form.rows = [{ avatarid: '', desc: '' }]
  formVisible.value = true
}

function openEdit(action: MultiavatarAction) {
  editingId.value = action.id
  editingAction.value = action
  form.name = action.name
  form.avatar_id = action.avatar_id
  form.description = action.description
  form.rows = action.multiavatar_config.length
    ? action.multiavatar_config.map((i) => ({ avatarid: i.avatarid, desc: i.desc || '' }))
    : [{ avatarid: '', desc: '' }]
  formVisible.value = true
}

async function submitForm() {
  if (!form.name.trim()) return ElMessage.warning('请填写名称')
  if (!form.avatar_id) return ElMessage.warning('请选择待机形象')

  const config = normalizedRows()
  const mismatch = config.find((r) => !modelsMatch(form.avatar_id, r.avatarid))
  if (mismatch) {
    return ElMessage.warning(
      `实时切换形象 ${mismatch.avatarid} 的模型类型与待机形象不一致`
    )
  }

  saving.value = true
  try {
    // 载荷映射（本地 snake_case / 云端 camelCase）与 customConfig 回传都在统一出口里
    await saveAction(livestream.serviceConfig, {
      id: editingId.value ?? undefined,
      name: form.name.trim(),
      description: form.description,
      avatarId: form.avatar_id,
      multiavatar: config,
      existingCustomConfig: editingAction.value?.custom_config,
    })
    ElMessage.success(editingId.value === null ? '已创建' : '已保存')
    formVisible.value = false
    await store.fetchAll()
  } catch (err: any) {
    ElMessage.error(err.message || '保存失败')
  } finally {
    saving.value = false
  }
}

function openView(action: MultiavatarAction) {
  viewing.value = action
  viewVisible.value = true
}

// ── 删除 / 使用 ─────────────────────────────────────────────

async function handleDelete(action: MultiavatarAction) {
  try {
    await ElMessageBox.confirm(`确认删除动作编排「${action.name}」？`, '删除', { type: 'warning' })
  } catch {
    return // 用户取消
  }
  try {
    await deleteAction(livestream.serviceConfig, action.id)
    ElMessage.success('已删除')
    await store.fetchAll()
  } catch (err: any) {
    ElMessage.error(err.message || '删除失败')
  }
}

/** 跳转直播控制台，带上待机形象与 multiavatar_config 预选 */
function handleUse(action: MultiavatarAction) {
  const model = avatarsStore.modelTypeOf(action.avatar_id)
  router.push({
    path: '/',
    query: {
      avatar: action.avatar_id,
      ...(model ? { model } : {}),
      ...(action.multiavatar_config.length
        ? { multiavatar_config: JSON.stringify(action.multiavatar_config) }
        : {}),
    },
  })
}
</script>

<style scoped>
.list-meta {
  margin: 0 0 14px;
  font-size: 11px;
  color: var(--muted);
}

.action-card__thumb {
  display: block;
  width: 100%;
  aspect-ratio: 1 / 1;
  background: #f5f7fa;
}

.action-card__ph {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  aspect-ratio: 1 / 1;
  color: #c2cad9;
  background: #f5f7fa;
}

.action-card__body {
  padding: 12px;
}

.action-card__title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.action-card__name {
  font-size: 13px;
  font-weight: 650;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.action-card__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  font-size: 11px;
  color: var(--muted);
}
.action-card__meta code {
  font-size: 10px;
  color: var(--muted);
}

.action-card__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 8px;
  min-height: 24px;
}

.action-card__desc {
  margin-top: 8px;
  font-size: 11px;
  line-height: 1.6;
  color: #55617a;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.action-card__actions {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 8px 12px;
  border-top: 1px solid var(--line);
}

.action-card__actions .el-button + .el-button {
  margin-left: 0;
}

.action-card__actions .el-button--danger {
  margin-left: auto;
}
</style>
