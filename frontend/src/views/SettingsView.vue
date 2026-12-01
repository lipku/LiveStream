<template>
  <div>
    <PageTitle
      eyebrow="SYSTEM"
      title="系统配置"
      description="配置数字人服务（本地 LiveTalking 或云服务）、大模型与向量服务、以及本地 TTS 合成服务。修改后点「应用并重启服务」生效。"
    >
      <template #actions>
        <el-button @click="handleReset">重置</el-button>
        <el-button type="warning" :loading="reloading" @click="handleReload">应用并重启服务</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存配置</el-button>
      </template>
    </PageTitle>

    <el-card style="margin-bottom: 14px">
      <template #header>
        <span><el-icon><Connection /></el-icon> 服务连接</span>
        <el-button
          v-if="form.livetalking_mode === 'cloud'"
          size="small"
          style="float: right"
          :loading="testingCloud"
          @click="handleTestCloud"
        >
          测试连接
        </el-button>
      </template>
      <el-form :model="form" label-width="160px" style="max-width: 600px">
        <el-form-item label="数字人服务">
          <el-radio-group v-model="form.livetalking_mode">
            <el-radio value="local">本地 LiveTalking</el-radio>
            <el-radio value="cloud">云服务</el-radio>
          </el-radio-group>
        </el-form-item>

        <template v-if="form.livetalking_mode === 'local'">
          <el-form-item label="LiveTalking URL">
            <el-input v-model="form.livetalking_base_url" placeholder="http://127.0.0.1:8010" />
          </el-form-item>
          <el-form-item label="输出方式">
            <el-select v-model="form.livetalking_transport" style="width: 100%">
              <el-option label="WebRTC（浏览器直连播放）" value="webrtc" />
              <el-option label="虚拟摄像头（virtualcam）" value="virtualcam" />
              <!-- <el-option label="RTMP 推流" value="rtmp" />
              <el-option label="WebRTC 推流（rtcpush）" value="rtcpush" />
              <el-option label="LiveKit" value="livekit" /> -->
            </el-select>
            <span style="color: #8390a5; font-size: 11px">
              需与 LiveTalking 启动时的 --transport 一致。非 WebRTC 时浏览器不播放视频
            </span>
          </el-form-item>
        </template>

        <template v-else>
          <el-form-item label="云服务 API 地址">
            <el-input v-model="form.cloud_base_url" placeholder="https://www.livetalking.top/api" />
            <div class="form-hint">
              接口路径直接拼接在其后，例如
              {{ (form.cloud_base_url || DEFAULT_CLOUD_BASE_URL).replace(/\/+$/, '') }}/stream/offer
            </div>
          </el-form-item>
          <el-form-item label="Token">
            <el-input v-model="form.cloud_token" type="password" show-password placeholder="云平台申请的 x-token" />
            <div class="form-hint">
              在
              <el-link type="primary" href="https://www.livetalking.top" target="_blank" rel="noopener">
                https://www.livetalking.top
              </el-link>
              获取 Token，随请求头 x-token 发送；云服务仅支持 WebRTC 输出
            </div>
          </el-form-item>
          <el-alert
            v-if="cloudTestResult"
            :type="cloudTestResult.ok ? 'success' : 'error'"
            :title="cloudTestResult.message"
            :closable="false"
            show-icon
          />
        </template>
      </el-form>
    </el-card>

    <el-card style="margin-bottom: 14px">
      <template #header>
        <span><el-icon><Cpu /></el-icon> LLM 配置</span>
        <el-button size="small" style="float: right" :loading="testingLLM" @click="handleTestLLM">
          测试连接
        </el-button>
      </template>
      <el-form :model="form" label-width="160px" style="max-width: 600px">
        <el-form-item label="供应商">
          <el-select v-model="llmProvider" style="width: 100%" @change="applyLlmProvider">
            <el-option v-for="p in PROVIDERS" :key="p.value" :label="p.label" :value="p.value" />
          </el-select>
          <div v-if="currentLlmProvider?.apiKeyUrl" class="form-hint">
            还没有 API Key？
            <el-link
              type="primary"
              :href="currentLlmProvider.apiKeyUrl"
              target="_blank"
              rel="noopener"
            >
              注册 / 获取 API Key
            </el-link>
            · 切换供应商后请填写对应的 Key
          </div>
        </el-form-item>
        <el-form-item label="API Key">
          <el-input v-model="form.llm_api_key" type="password" show-password placeholder="sk-..." />
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="form.llm_base_url" placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1" />
        </el-form-item>
        <el-form-item label="Model">
          <div class="model-row">
            <el-select
              v-model="form.llm_model"
              filterable
              allow-create
              default-first-option
              clearable
              placeholder="点「获取」拉取模型，或手动输入"
              style="flex: 1"
            >
              <el-option v-for="m in llmModelOptions" :key="m" :label="m" :value="m" />
            </el-select>
            <el-button :loading="fetchingLlmModels" @click="handleFetchLlmModels">获取</el-button>
          </div>
          <div class="form-hint">模型列表来自供应商的 /models 接口，也可以直接输入模型名</div>
        </el-form-item>
      </el-form>
      <el-alert
        v-if="llmTestResult"
        :type="llmTestResult.ok ? 'success' : 'error'"
        :title="llmTestResult.message"
        :closable="false"
        show-icon
      />
      <div v-else style="color: #8390a5; font-size: 11px">测试使用表单当前填写的内容，无需先保存</div>
    </el-card>

    <el-card style="margin-bottom: 14px">
      <template #header>
        <span><el-icon><Box /></el-icon> Embedding 配置</span>
        <el-button size="small" style="float: right" :loading="testingEmbedding" @click="handleTestEmbedding">
          测试连接
        </el-button>
      </template>
      <el-form :model="form" label-width="160px" style="max-width: 600px">
        <el-form-item label="供应商">
          <el-select v-model="embeddingProvider" style="width: 100%" @change="applyEmbeddingProvider">
            <el-option
              v-for="p in EMBEDDING_PROVIDERS"
              :key="p.value"
              :label="p.label"
              :value="p.value"
              :disabled="!p.embeddingSupported"
            />
          </el-select>
          <div v-if="currentEmbeddingProvider?.apiKeyUrl" class="form-hint">
            还没有 API Key？
            <el-link
              type="primary"
              :href="currentEmbeddingProvider.apiKeyUrl"
              target="_blank"
              rel="noopener"
            >
              注册 / 获取 API Key
            </el-link>
            · DeepSeek 暂不提供 Embedding 接口
          </div>
        </el-form-item>
        <el-form-item label="API Key">
          <el-input v-model="form.embedding_api_key" type="password" show-password placeholder="sk-..." />
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="form.embedding_base_url" placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1" />
        </el-form-item>
        <el-form-item label="Model">
          <div class="model-row">
            <el-select
              v-model="form.embedding_model"
              filterable
              allow-create
              default-first-option
              clearable
              placeholder="点「获取」拉取模型，或手动输入"
              style="flex: 1"
            >
              <el-option v-for="m in embeddingModelOptions" :key="m" :label="m" :value="m" />
            </el-select>
            <el-button :loading="fetchingEmbeddingModels" @click="handleFetchEmbeddingModels">获取</el-button>
          </div>
          <div class="form-hint">模型列表来自供应商的 /models 接口，也可以直接输入模型名</div>
        </el-form-item>
      </el-form>
      <el-alert
        v-if="embeddingTestResult"
        :type="embeddingTestResult.ok ? 'success' : 'error'"
        :title="embeddingTestResult.message"
        :closable="false"
        show-icon
      />
      <div v-else style="color: #8390a5; font-size: 11px">测试使用表单当前填写的内容，无需先保存</div>
    </el-card>

    <el-card style="margin-bottom: 14px">
      <template #header>
        <span><el-icon><Microphone /></el-icon> TTS 本地服务</span>
        <el-button size="small" style="float: right" :loading="testingTTS" @click="handleTestTTS">
          测试合成
        </el-button>
      </template>

      <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px">
        <template #title>
          本地 TTS 服务需单独下载运行：
          <el-link
            type="primary"
            href="https://github.com/0xShug0/audio.cpp/releases"
            target="_blank"
            rel="noopener"
          >
            audio.cpp Releases
          </el-link>
          （Windows 建议选 x64 CPU portable）。启动后把 /v1/audio/speech 地址填入下方。
        </template>
      </el-alert>

      <el-form :model="form" label-width="160px" style="max-width: 600px">
        <el-form-item label="启用 TTS 本地服务">
          <el-switch v-model="form.tts_enabled" />
          <span style="margin-left: 12px; color: #8390a5; font-size: 11px">开启后，文本会先合成为音频再进入播放队列</span>
        </el-form-item>
        <el-form-item label="接口地址">
          <el-input v-model="form.tts_base_url" placeholder="http://127.0.0.1:8080/v1/audio/speech" />
        </el-form-item>
        <el-form-item label="TTS Model">
          <!-- 无默认值：点「获取」从服务端 /v1/models 拉取第一个 model id -->
          <el-input v-model="form.tts_model" placeholder="点击右侧「获取」从服务拉取">
            <template #append>
              <el-button :loading="fetchingModels" @click="handleFetchModels">获取</el-button>
            </template>
          </el-input>
        </el-form-item>
        <!-- 测试专用：用上传的参考音频做音色克隆，不再使用固定音色 -->
        <el-form-item label="测试参考音频">
          <el-upload
            :before-upload="handleTtsTestFileSelect"
            :show-file-list="!!ttsTestFile"
            :file-list="ttsTestFileList"
            accept=".wav,audio/wav,audio/x-wav"
          >
            <el-button plain>选择 wav 文件</el-button>
          </el-upload>
          <div style="color: #8390a5; font-size: 11px; line-height: 1.6">
            测试会用它做一次音色克隆；仅支持 wav，大小不超过 5 MB
          </div>
        </el-form-item>
        <el-form-item label="参考文本">
          <el-input
            v-model="ttsTestRefText"
            placeholder="参考音频对应的文字（可选，提升克隆效果）"
          />
        </el-form-item>
      </el-form>
      <el-alert
        v-if="ttsTestResult"
        :type="ttsTestResult.ok ? 'success' : 'error'"
        :title="ttsTestResult.message"
        :closable="false"
        show-icon
      />
      <div v-else style="color: #8390a5; font-size: 11px">
        测试使用表单当前填写的内容和你选择的参考音频，无需先保存。直播使用的音色在「音色管理」中添加、在「直播控制」页选择
      </div>
    </el-card>

  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import type { UploadFile } from 'element-plus'
import {
  getSettings, updateSettings, reloadSettings,
  testLLM, testEmbedding, listLlmModels, listEmbeddingModels,
  listTtsModels, testTts, type ServiceTestResult, type AppSettingsData,
} from '@/api/settings'
import { testCloudConnection } from '@/api/cloud'
import PageTitle from '@/components/layout/PageTitle.vue'
import { PROVIDERS, EMBEDDING_PROVIDERS, inferProvider } from '@/constants/providers'
import { useLivestreamStore } from '@/stores/livestream'

const livestream = useLivestreamStore()
const saving = ref(false)
const reloading = ref(false)

const testingLLM = ref(false)
const testingEmbedding = ref(false)
const testingTTS = ref(false)
const testingCloud = ref(false)
const fetchingModels = ref(false)
const llmTestResult = ref<ServiceTestResult | null>(null)
const embeddingTestResult = ref<ServiceTestResult | null>(null)
const ttsTestResult = ref<ServiceTestResult | null>(null)
const cloudTestResult = ref<{ ok: boolean; message: string } | null>(null)
/** TTS 测试用的参考音频（音色克隆），仅用于测试，不写入音色库 */
const ttsTestFile = ref<File | null>(null)
const ttsTestRefText = ref('')
const ttsTestFileList = computed(() =>
  ttsTestFile.value ? [{ name: ttsTestFile.value.name, uid: 1 }] : []
)

/** 云服务默认 API 地址（云平台），Token 在同一站点申请 */
const DEFAULT_CLOUD_BASE_URL = 'https://www.livetalking.top/api'

const form = reactive({
  livetalking_mode: 'local' as 'local' | 'cloud',
  livetalking_base_url: '',
  cloud_base_url: DEFAULT_CLOUD_BASE_URL,
  cloud_token: '',
  livetalking_transport: 'webrtc',
  llm_api_key: '',
  llm_base_url: '',
  llm_model: '',
  embedding_api_key: '',
  embedding_base_url: '',
  embedding_model: '',
  tts_enabled: false,
  tts_base_url: '',
  tts_model: '',
  // tts_voice_id 不在这里：它由「直播控制」页的音色选择维护，
  // 放进表单会被「保存配置」用页面加载时的旧值覆盖。
})

/** 服务连接相关字段：变化时需要重建后端客户端，保存后自动触发一次重载 */
const SERVICE_KEYS = [  'livetalking_mode',
  'livetalking_base_url',
  'cloud_base_url',
  'cloud_token',
  'livetalking_transport',
] as const
/** 载入时的服务连接快照，用于判断「保存配置」是否需要重载后端 */
let serviceSnapshot = ''

// 供应商列表维护在 src/constants/providers.ts，新增供应商只需改那个文件
const llmProvider = ref('qwen')
const embeddingProvider = ref('qwen')
const fetchingLlmModels = ref(false)
const fetchingEmbeddingModels = ref(false)
const llmModels = ref<string[]>([])
const embeddingModels = ref<string[]>([])

const currentLlmProvider = computed(() => PROVIDERS.find((p) => p.value === llmProvider.value))
const currentEmbeddingProvider = computed(() =>
  PROVIDERS.find((p) => p.value === embeddingProvider.value)
)

/** 下拉候选 = 接口拉到的列表 + 当前已填模型（保证旧配置能正常回显） */
const llmModelOptions = computed(() => {
  const set = new Set(llmModels.value)
  if (form.llm_model) set.add(form.llm_model)
  return Array.from(set)
})
const embeddingModelOptions = computed(() => {
  const set = new Set(embeddingModels.value)
  if (form.embedding_model) set.add(form.embedding_model)
  return Array.from(set)
})

// 手动改 Base URL 时同步供应商下拉，避免显示与实际地址不一致
watch(
  () => form.llm_base_url,
  (url) => { llmProvider.value = inferProvider(url) },
)
watch(
  () => form.embedding_base_url,
  (url) => {
    const p = inferProvider(url)
    embeddingProvider.value = p === 'deepseek' ? 'custom' : p
  },
)

function applyLlmProvider(value: string | number | boolean | undefined) {
  llmModels.value = []
  const p = PROVIDERS.find((x) => x.value === value)
  if (!p || p.value === 'custom') return
  form.llm_base_url = p.baseUrl
  form.llm_model = p.defaultLlmModel || ''
}

function applyEmbeddingProvider(value: string | number | boolean | undefined) {
  embeddingModels.value = []
  const p = PROVIDERS.find((x) => x.value === value)
  if (!p || p.value === 'custom') return
  form.embedding_base_url = p.baseUrl
  form.embedding_model = p.defaultEmbeddingModel || ''
}

/** 「获取」：从供应商 /models 拉取模型列表（用表单当前 Key / Base URL） */
async function handleFetchLlmModels() {
  if (!form.llm_base_url.trim()) {
    ElMessage.warning('请先填写 Base URL')
    return
  }
  if (!form.llm_api_key.trim()) {
    ElMessage.warning('请先填写 API Key')
    return
  }
  fetchingLlmModels.value = true
  try {
    const res = await listLlmModels({
      llm_api_key: form.llm_api_key,
      llm_base_url: form.llm_base_url,
    })
    llmModels.value = res.models || []
    if (res.ok) {
      // 仅在当前为空时自动选第一个，避免覆盖已有配置
      if (!form.llm_model && res.models.length) form.llm_model = res.models[0]
      ElMessage.success(res.message)
    } else {
      ElMessage.warning(res.message)
    }
  } catch { /* error handled by interceptor */ }
  finally { fetchingLlmModels.value = false }
}

async function handleFetchEmbeddingModels() {
  if (!form.embedding_base_url.trim()) {
    ElMessage.warning('请先填写 Base URL')
    return
  }
  if (!form.embedding_api_key.trim()) {
    ElMessage.warning('请先填写 API Key')
    return
  }
  fetchingEmbeddingModels.value = true
  try {
    const res = await listEmbeddingModels({
      embedding_api_key: form.embedding_api_key,
      embedding_base_url: form.embedding_base_url,
    })
    embeddingModels.value = res.models || []
    if (res.ok) {
      if (!form.embedding_model && res.models.length) form.embedding_model = res.models[0]
      ElMessage.success(res.message)
    } else {
      ElMessage.warning(res.message)
    }
  } catch { /* error handled by interceptor */ }
  finally { fetchingEmbeddingModels.value = false }
}

/** 读取配置填入表单；tts_voice_id 由「直播控制」页维护，不属于本页表单 */
async function loadForm() {
  const s = await getSettings()
  Object.assign(form, s)
  // tts_voice_id 由「直播控制」的音色选择维护，放进本页表单会被旧值覆盖
  delete (form as Record<string, unknown>).tts_voice_id
  // 云服务地址留空时给出云平台默认值，用户只需填 Token
  if (!form.cloud_base_url) form.cloud_base_url = DEFAULT_CLOUD_BASE_URL
  // 供应商由 Base URL 反推；Embedding 不支持 DeepSeek，回显为自定义
  llmProvider.value = inferProvider(s.llm_base_url)
  const embProvider = inferProvider(s.embedding_base_url)
  embeddingProvider.value = embProvider === 'deepseek' ? 'custom' : embProvider
  llmModels.value = []
  embeddingModels.value = []
  serviceSnapshot = serviceSignature()
  cloudTestResult.value = null
}

/** 服务连接字段的快照，用于判断保存后是否需要重载后端 */
function serviceSignature(): string {
  return SERVICE_KEYS.map((k) => String(form[k] ?? '')).join('\u0001')
}

/** 云服务连通性测试：浏览器直连，同时验证 Token 与 CORS */
async function handleTestCloud() {
  testingCloud.value = true
  cloudTestResult.value = null
  try {
    cloudTestResult.value = await testCloudConnection({
      baseUrl: form.cloud_base_url,
      token: form.cloud_token,
    })
  } catch (err: any) {
    cloudTestResult.value = { ok: false, message: err?.message || '连接失败' }
  } finally {
    testingCloud.value = false
  }
}

onMounted(async () => {
  try {
    await loadForm()
  } catch { /* ignore */ }
})

/** 校验并保存；返回最新配置（校验失败返回 null） */
async function saveForm(): Promise<AppSettingsData | null> {
  if (form.livetalking_mode === 'cloud') {
    if (!form.cloud_base_url.trim()) {
      ElMessage.warning('请填写云服务 API 地址')
      return null
    }
    if (!form.cloud_token.trim()) {
      ElMessage.warning('请填写云服务 Token')
      return null
    }
  }
  const updated = await updateSettings(form)
  // 立即同步到 store：其他页面被 keep-alive 缓存，不会重新读取配置
  livestream.setLtConfig(updated)
  return updated
}

async function handleSave() {
  saving.value = true
  try {
    const updated = await saveForm()
    if (!updated) return
    // 服务连接变化时必须重载后端，否则会出现「前端走云、后端连本地」的错配
    const changed = serviceSignature() !== serviceSnapshot
    if (changed) {
      await reloadSettings()
      serviceSnapshot = serviceSignature()
      ElMessage.success('配置已保存，数字人服务已切换')
    } else {
      ElMessage.success('配置已保存')
    }
  } catch { /* error handled by interceptor */ }
  finally {
    saving.value = false
  }
}

async function handleReload() {
  reloading.value = true
  try {
    const updated = await saveForm()
    if (!updated) return
    await reloadSettings()
    serviceSnapshot = serviceSignature()
    ElMessage.success('配置已应用，数字人服务、LLM 和 Embedding 已重载')
  } catch { /* error handled by interceptor */ }
  finally {
    reloading.value = false
  }
}

async function handleReset() {
  try {
    await loadForm()
  } catch { /* ignore */ }
  llmTestResult.value = null
  embeddingTestResult.value = null
  ttsTestResult.value = null
  ttsTestFile.value = null
  ttsTestRefText.value = ''
}

async function handleTestLLM() {
  testingLLM.value = true
  llmTestResult.value = null
  try {
    llmTestResult.value = await testLLM({
      llm_api_key: form.llm_api_key,
      llm_base_url: form.llm_base_url,
      llm_model: form.llm_model,
    })
  } catch { /* error handled by interceptor */ }
  finally {
    testingLLM.value = false
  }
}

async function handleTestEmbedding() {
  testingEmbedding.value = true
  embeddingTestResult.value = null
  try {
    embeddingTestResult.value = await testEmbedding({
      embedding_api_key: form.embedding_api_key,
      embedding_base_url: form.embedding_base_url,
      embedding_model: form.embedding_model,
    })
  } catch { /* error handled by interceptor */ }
  finally {
    testingEmbedding.value = false
  }
}

/** 「获取」：从 /v1/models 取第一个 model id 填入表单 */
async function handleFetchModels() {
  fetchingModels.value = true
  ttsTestResult.value = null
  try {
    const res = await listTtsModels({ tts_base_url: form.tts_base_url })
    if (res.model) form.tts_model = res.model
    ttsTestResult.value = res
  } catch { /* error handled by interceptor */ }
  finally {
    fetchingModels.value = false
  }
}

/** 测试参考音频：只接受 wav，且不超过后端 voice_ref 的 5 MB 上限 */
function handleTtsTestFileSelect(file: UploadFile) {
  if (!file.name.toLowerCase().endsWith('.wav')) {
    ElMessage.warning('测试参考音频只支持 wav 格式')
    return false
  }
  if (file.size && file.size > 5 * 1024 * 1024) {
    ElMessage.warning('参考音频请控制在 5 MB 以内')
    return false
  }
  ttsTestFile.value = file as unknown as File
  return false
}

/** 测试合成：用上传的参考音频做音色克隆（不再使用固定的 edgetts 音色） */
async function handleTestTTS() {
  if (!ttsTestFile.value) {
    ElMessage.warning('请先选择测试用的参考音频（wav）')
    return
  }
  testingTTS.value = true
  ttsTestResult.value = null
  try {
    ttsTestResult.value = await testTts({
      tts_base_url: form.tts_base_url,
      tts_model: form.tts_model,
      reference_text: ttsTestRefText.value,
      file: ttsTestFile.value,
    })
  } catch { /* error handled by interceptor */ }
  finally {
    testingTTS.value = false
  }
}
</script>

<style scoped>
/* 模型 + 「获取」按钮同一行 */
.model-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

/* 供应商下方的注册链接 / 字段说明 */
.form-hint {
  width: 100%;
  margin-top: 4px;
  font-size: 11px;
  line-height: 1.6;
  color: #8390a5;
}
</style>
