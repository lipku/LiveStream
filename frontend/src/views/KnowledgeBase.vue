<template>
  <div>
    <PageTitle
      eyebrow="CONTENT KNOWLEDGE"
      title="知识库"
      description="把产品资料、常见问题沉淀为可检索的知识资产，数字人回答弹幕时会优先使用这里的内容。"
    >
      <template #actions>
        <el-button type="danger" plain :loading="clearing" @click="handleClearAll">
          <el-icon><Delete /></el-icon> 清空知识库
        </el-button>
        <el-button :loading="rebuilding" @click="handleRebuild">
          <el-icon><Refresh /></el-icon> 重建索引
        </el-button>
      </template>
    </PageTitle>

    <div class="kb-layout">
      <!-- ── 左栏：录入 ── -->
      <section class="panel kb-form">
        <div class="panel-heading">
          <div>
            <h2>添加知识</h2>
            <p>粘贴文本或上传文档文件</p>
          </div>
        </div>

        <div class="field">
          <span class="field-label">文档标题</span>
          <el-input v-model="newDocTitle" placeholder="例如：春季修护面霜产品说明" maxlength="200" />
        </div>

        <div class="field">
          <span class="field-label">文档内容</span>
          <el-input
            v-model="newDocContent"
            type="textarea"
            :rows="10"
            placeholder="粘贴文档内容…"
          />
        </div>

        <el-button
          type="primary"
          style="width: 100%"
          :disabled="!newDocTitle || !newDocContent"
          :loading="adding"
          @click="handleAddText"
        >
          添加文本
        </el-button>

        <div class="kb-divider"><span>或</span></div>

        <el-upload
          :before-upload="handleFileUpload"
          :show-file-list="false"
          accept=".txt,.md,.pdf"
        >
          <el-button plain style="width: 100%" :loading="uploading">
            <el-icon><Upload /></el-icon> 上传文档文件
          </el-button>
        </el-upload>
        <p class="kb-hint">支持 .txt / .md / .pdf，上传后自动切分并写入向量索引</p>
      </section>

      <!-- ── 右栏：列表 + 详情 ── -->
      <section class="panel kb-list">
        <div class="panel-heading">
          <div>
            <h2>文档列表</h2>
            <p>共 {{ store.documents.length }} 份资料 · 点击查看完整内容</p>
          </div>
          <el-button size="small" :loading="store.loading" @click="store.fetchAll()">刷新</el-button>
        </div>

        <div v-loading="store.loading" class="kb-body">
          <el-empty
            v-if="!store.loading && !store.documents.length"
            description="还没有资料，先在左侧添加一条"
            :image-size="70"
          />

          <template v-else>
            <div class="doc-list">
              <button
                v-for="doc in store.documents"
                :key="doc.id"
                class="doc-row"
                :class="{ selected: doc.id === selectedId }"
                @click="selectedId = doc.id"
              >
                <span class="doc-type">{{ doc.source_type || 'text' }}</span>
                <span class="doc-main">
                  <b>{{ doc.title }}</b>
                  <small>{{ doc.content_preview || '（无内容预览）' }}</small>
                </span>
                <span class="doc-chunks">{{ doc.chunk_count }} 块</span>
                <span class="doc-del" title="删除" @click.stop="handleDelete(doc.id)">
                  <el-icon :size="13"><Delete /></el-icon>
                </span>
              </button>
            </div>

            <div v-if="selectedDoc" class="doc-detail">
              <div class="doc-detail__head">
                <b>{{ selectedDoc.title }}</b>
                <span class="doc-type">{{ selectedDoc.source_type || 'text' }}</span>
                <span class="doc-chunks">{{ selectedDoc.chunk_count }} 块</span>
              </div>
              <p class="doc-detail__text">
                {{ selectedDoc.content_preview || '（该资料没有可展示的文本内容）' }}
              </p>
            </div>
          </template>
        </div>
      </section>
    </div>

    <!-- ── 问答测试：验证检索效果与数字人的实际回答 ── -->
    <section class="panel kb-test">
      <div class="panel-heading">
        <div>
          <h2>问答测试</h2>
          <p>模拟一条观众提问，查看检索到的片段与数字人会怎么回答</p>
        </div>
        <div class="kb-test__k">
          <span class="field-label">召回片段</span>
          <el-input-number
            v-model="testK"
            :min="1"
            :max="10"
            size="small"
            controls-position="right"
            style="width: 96px"
          />
        </div>
      </div>

      <div class="kb-query">
        <el-input
          v-model="testQuery"
          placeholder="例如：这款面霜适合敏感肌吗？"
          clearable
          @keyup.enter="handleTest"
        />
        <el-button
          type="primary"
          :loading="testing"
          :disabled="!testQuery.trim()"
          @click="handleTest"
        >
          提问
        </el-button>
      </div>

      <template v-if="testResult">
        <el-alert
          v-if="testResult.message"
          class="kb-test__alert"
          :title="testResult.message"
          type="warning"
          :closable="false"
          show-icon
        />

        <div class="kb-answer">
          <div class="kb-answer__head">
            <span class="field-label">数字人回答</span>
            <span class="kb-answer__tag" :class="{ off: !testResult.answer }">
              {{ testResult.answer ? '结合知识库生成' : '未生成回答' }}
            </span>
          </div>
          <p class="kb-answer__text" :class="{ muted: !testResult.answer }">
            {{ testResult.answer || '（没有拿到回答，看上方提示排查）' }}
          </p>
        </div>

        <div class="kb-hits">
          <div class="kb-hits__head">
            命中片段 {{ testResult.chunks.length }} 条
            <span class="kb-hits__tip">距离越小越相关</span>
          </div>
          <p v-if="!testResult.chunks.length" class="kb-hits__empty">
            没有检索到内容，检查知识库里是否有相关资料
          </p>
          <div v-for="(c, i) in testResult.chunks" :key="i" class="kb-hit">
            <div class="kb-hit__head">
              <b>{{ c.title || '未命名资料' }}</b>
              <span>#{{ c.doc_id || '-' }} · 距离 {{ c.distance.toFixed(3) }}</span>
            </div>
            <p class="kb-hit__text">{{ c.content }}</p>
          </div>
        </div>
      </template>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { useKnowledgeStore } from '@/stores/knowledge'
import {
  clearDocuments,
  createDocument,
  uploadDocument,
  deleteDocument,
  rebuildIndex,
  testKnowledgeQA,
} from '@/api/knowledge'
import type { KnowledgeQAResult } from '@/types'
import PageTitle from '@/components/layout/PageTitle.vue'

const store = useKnowledgeStore()
const newDocTitle = ref('')
const newDocContent = ref('')
const adding = ref(false)
const uploading = ref(false)
const rebuilding = ref(false)
const clearing = ref(false)
/** 列表里选中的文档 id，右侧详情展示它 */
const selectedId = ref<number | null>(null)

// ── 问答测试 ──
const testQuery = ref('')
const testK = ref(3)
const testing = ref(false)
const testResult = ref<KnowledgeQAResult | null>(null)

onMounted(async () => {
  await store.fetchAll()
  selectFirst()
})

const selectedDoc = computed(() => store.documents.find((d) => d.id === selectedId.value) ?? null)

/** 列表加载/刷新后，默认选中第一条，避免右侧长期空白 */
function selectFirst() {
  if (!store.documents.some((d) => d.id === selectedId.value)) {
    selectedId.value = store.documents[0]?.id ?? null
  }
}

async function handleAddText() {
  adding.value = true
  try {
    await createDocument({
      title: newDocTitle.value,
      content: newDocContent.value,
      source_type: 'text',
    })
    ElMessage.success('已添加')
    newDocTitle.value = ''
    newDocContent.value = ''
    await store.fetchAll()
    selectFirst()
  } catch {
    // error handled
  } finally {
    adding.value = false
  }
}

async function handleFileUpload(file: UploadFile) {
  uploading.value = true
  try {
    await uploadDocument(file.name || 'unnamed', file as unknown as File)
    ElMessage.success('已上传')
    await store.fetchAll()
    selectFirst()
  } catch {
    // error handled
  } finally {
    uploading.value = false
  }
  return false
}

async function handleDelete(id: number) {
  try {
    await ElMessageBox.confirm('确认删除？', '提示', { type: 'warning' })
    await deleteDocument(id)
    ElMessage.success('已删除')
    await store.fetchAll()
    selectFirst()
  } catch {
    // cancelled or error
  }
}

async function handleRebuild() {
  rebuilding.value = true
  try {
    await rebuildIndex()
    ElMessage.success('索引已重建')
  } catch {
    // error handled
  } finally {
    rebuilding.value = false
  }
}

/** 清空知识库：文档记录、上传文件、向量索引一并删除，不可恢复 */
async function handleClearAll() {
  try {
    await ElMessageBox.confirm(
      `将删除全部 ${store.documents.length} 份资料、已上传的文件与向量索引，且不可恢复。确认清空？`,
      '清空知识库',
      { type: 'warning', confirmButtonText: '清空', cancelButtonText: '取消' }
    )
  } catch {
    return // 取消
  }

  clearing.value = true
  try {
    const res = await clearDocuments()
    ElMessage.success(`已清空 ${res.deleted} 份资料，删除 ${res.removed_files} 个文件`)
    testResult.value = null
    await store.fetchAll()
    selectFirst()
  } catch {
    // error handled
  } finally {
    clearing.value = false
  }
}

/** 问答测试：拿检索片段 + 数字人回答，不写进直播对话记忆 */
async function handleTest() {
  const query = testQuery.value.trim()
  if (!query) return

  testing.value = true
  try {
    testResult.value = await testKnowledgeQA({ query, k: testK.value })
  } catch {
    // error handled
  } finally {
    testing.value = false
  }
}
</script>

<style scoped>
.kb-layout {
  display: grid;
  grid-template-columns: 380px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

.kb-form {
  padding: 18px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 12px;
}
.field-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
}

.kb-divider {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 14px 0;
  color: var(--muted);
  font-size: 11px;
}
.kb-divider::before,
.kb-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--line);
}

/* el-upload 根元素默认 inline-flex，撑不满左栏，这里强制整宽 */
.kb-form :deep(.el-upload) {
  display: block;
  width: 100%;
}

.kb-hint {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.6;
}

/* ── 右栏 ── */
.kb-list {
  padding: 18px;
}

.kb-body {
  min-height: 200px;
}

.doc-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.doc-row {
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
.doc-row:hover {
  border-color: var(--el-color-primary-light-7);
  background: #fafbff;
}
.doc-row.selected {
  border-color: var(--el-color-primary-light-5);
  background: var(--blue-soft);
}

.doc-type {
  flex: none;
  padding: 2px 7px;
  border-radius: 5px;
  background: var(--slate-soft);
  color: #55617a;
  font-size: 10px;
  font-weight: 600;
  text-transform: uppercase;
}

.doc-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.doc-main b {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.doc-main small {
  font-size: 11px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-chunks {
  flex: none;
  font-size: 10px;
  color: var(--muted);
}

.doc-del {
  flex: none;
  width: 24px;
  height: 24px;
  display: grid;
  place-items: center;
  border-radius: 6px;
  color: var(--muted);
}
.doc-del:hover {
  background: var(--red-soft);
  color: var(--red);
}

/* ── 详情 ── */
.doc-detail {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}
.doc-detail__head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.doc-detail__head b {
  font-size: 13px;
  font-weight: 650;
  color: var(--ink);
}
.doc-detail__text {
  margin: 0;
  max-height: 320px;
  overflow-y: auto;
  padding: 12px 14px;
  border-radius: var(--radius-md);
  background: #f8fafd;
  font-size: 12px;
  line-height: 1.75;
  color: #3a465e;
  white-space: pre-wrap;
  word-break: break-word;
}

/* ── 问答测试 ── */
.kb-test {
  margin-top: 14px;
  padding: 18px;
}

.kb-test__k {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kb-query {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 10px;
}

.kb-test__alert {
  margin-top: 12px;
}

.kb-answer {
  margin-top: 14px;
  padding: 12px 14px;
  border: 1px solid var(--blue-soft);
  border-radius: var(--radius-md);
  background: #f7f8ff;
}
.kb-answer__head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.kb-answer__tag {
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--blue-soft);
  color: var(--blue-ink);
  font-size: 10px;
  font-weight: 600;
}
.kb-answer__tag.off {
  background: var(--slate-soft);
  color: var(--muted);
}
.kb-answer__text {
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--blue-ink);
  white-space: pre-wrap;
  word-break: break-word;
}
.kb-answer__text.muted {
  font-size: 12px;
  color: var(--muted);
}

.kb-hits {
  margin-top: 14px;
}
.kb-hits__head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
}
.kb-hits__tip {
  font-weight: 400;
}
.kb-hits__empty {
  margin: 0;
  font-size: 12px;
  color: var(--muted);
}

.kb-hit {
  margin-bottom: 6px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
}
.kb-hit__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 4px;
}
.kb-hit__head b {
  font-size: 12px;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.kb-hit__head span {
  flex: none;
  font-size: 10px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}
.kb-hit__text {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: #3a465e;
  white-space: pre-wrap;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

@media (max-width: 1280px) {
  .kb-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
