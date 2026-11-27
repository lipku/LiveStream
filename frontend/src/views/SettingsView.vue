<template>
  <div>
    <PageTitle
      eyebrow="SYSTEM"
      title="系统配置"
      description="配置 LiveTalking 引擎地址、大模型与向量服务、以及本地 TTS 合成服务。修改后点「应用并重启服务」生效。"
    >
      <template #actions>
        <el-button @click="handleReset">重置</el-button>
        <el-button type="warning" :loading="reloading" @click="handleReload">应用并重启服务</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存配置</el-button>
      </template>
    </PageTitle>

    <el-card style="margin-bottom: 14px">
      <template #header><span><el-icon><Connection /></el-icon> 服务连接</span></template>
      <el-form :model="form" label-width="160px" style="max-width: 600px">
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
        <el-form-item label="API Key">
          <el-input v-model="form.llm_api_key" type="password" show-password placeholder="sk-..." />
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="form.llm_base_url" placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1" />
        </el-form-item>
        <el-form-item label="Model">
          <el-input v-model="form.llm_model" placeholder="qwen-plus" />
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
        <el-form-item label="API Key">
          <el-input v-model="form.embedding_api_key" type="password" show-password placeholder="sk-..." />
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="form.embedding_base_url" placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1" />
        </el-form-item>
        <el-form-item label="Model">
          <el-input v-model="form.embedding_model" placeholder="text-embedding-v4" />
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
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import type { UploadFile } from 'element-plus'
import {
  getSettings, updateSettings, reloadSettings,
  testLLM, testEmbedding, listTtsModels, testTts, type ServiceTestResult,
} from '@/api/settings'
import PageTitle from '@/components/layout/PageTitle.vue'
import { useLivestreamStore } from '@/stores/livestream'

const livestream = useLivestreamStore()
const saving = ref(false)
const reloading = ref(false)

const testingLLM = ref(false)
const testingEmbedding = ref(false)
const testingTTS = ref(false)
const fetchingModels = ref(false)
const llmTestResult = ref<ServiceTestResult | null>(null)
const embeddingTestResult = ref<ServiceTestResult | null>(null)
const ttsTestResult = ref<ServiceTestResult | null>(null)
/** TTS 测试用的参考音频（音色克隆），仅用于测试，不写入音色库 */
const ttsTestFile = ref<File | null>(null)
const ttsTestRefText = ref('')
const ttsTestFileList = computed(() =>
  ttsTestFile.value ? [{ name: ttsTestFile.value.name, uid: 1 }] : []
)

const form = reactive({
  livetalking_base_url: '',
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

/** 读取配置填入表单；tts_voice_id 由「直播控制」页维护，不属于本页表单 */
async function loadForm() {
  const s = await getSettings()
  Object.assign(form, s)
  delete (form as Record<string, unknown>).tts_voice_id
}

onMounted(async () => {
  try {
    await loadForm()
  } catch { /* ignore */ }
})

async function handleSave() {
  saving.value = true
  try {
    const updated = await updateSettings(form)
    // 立即同步到 store：其他页面被 keep-alive 缓存，不会重新读取配置
    livestream.setLtConfig(updated.livetalking_base_url, updated.livetalking_transport)
    ElMessage.success('配置已保存')
  } finally {
    saving.value = false
  }
}

async function handleReload() {
  reloading.value = true
  try {
    const updated = await updateSettings(form)
    livestream.setLtConfig(updated.livetalking_base_url, updated.livetalking_transport)
    await reloadSettings()
    ElMessage.success('配置已应用，LLM 和 Embedding 已重载')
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
