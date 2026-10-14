<template>
  <div>
    <h1 style="margin: 0 0 20px 0; font-size: 22px">直播控制面板</h1>

    <!-- 形象管理 / 动作编排页「使用」跳转带来的预选 -->
    <el-alert v-if="preset.avatar" type="info" style="margin-bottom: 16px" @close="clearPreset">
      <template #title>
        已预选形象 <code>{{ preset.avatar }}</code>
        <template v-if="preset.model"> · 模型 {{ preset.model }}</template>
        <template v-if="presetSwitchable"> · {{ presetSwitchable }} 个可切换形象</template>
        <span style="color: #909399">
          （<template v-if="store.useWebrtc">开始直播时生效</template>
          <template v-else>仅在 WebRTC 输出方式下生效</template>）
        </span>
      </template>
    </el-alert>

    <!-- 控制按钮 -->
    <el-card style="margin-bottom: 20px">
      <el-row :gutter="16" align="middle">
        <!-- 平台 -->
        <el-col :span="4">
          <el-select v-model="platform" :disabled="store.running" size="default" style="width: 100%">
            <el-option label="抖音" value="douyin" />
            <el-option label="视频号" value="wxlive" />
            <el-option label="B站" value="bilibili" />
            <el-option label="TikTok" value="tiktok" />
            <el-option label="淘宝" value="taobao" />
          </el-select>
        </el-col>
        <!-- 房间号（B 站需要）；TikTok 需要用户名 unique_id -->
        <el-col v-if="needRoomId" :span="4">
          <el-input
            v-model="roomId"
            :placeholder="platform === 'tiktok' ? 'TikTok 用户名' : '房间号'"
            size="default"
            :disabled="store.running"
          />
        </el-col>
        <!-- 音色（启用 TTS 本地服务时才显示；合成时用选中的音色） -->
        <el-col v-if="ttsEnabled" :span="4">
          <el-select
            v-model="voiceChoice"
            placeholder="选择音色"
            size="default"
            style="width: 100%"
            :loading="voicesStore.loading"
            :disabled="savingVoice"
            @change="handleVoiceChange"
          >
            <el-option label="服务端默认音色" value="default" />
            <el-option v-for="v in voicesStore.voices" :key="v.id" :label="v.name" :value="v.id" />
          </el-select>
        </el-col>
        <!-- 控制按钮 -->
        <el-col :span="5">
          <el-button
            v-if="!store.running"
            type="success"
            :disabled="!canStart"
            :loading="connecting"
            @click="handleStart"
          >
            <el-icon><VideoPlay /></el-icon> 开始直播
          </el-button>
          <el-button v-else type="danger" @click="handleStop">
            <el-icon><VideoPause /></el-icon> 停止直播
          </el-button>
        </el-col>
        <el-col :span="hintSpan">
          <span style="color: #909399; font-size: 13px">
            <template v-if="store.useWebrtc">
              数字人视频由本机直连 LiveTalking（{{ store.ltBaseUrl }}）建立 WebRTC 连接
            </template>
            <template v-else>
              输出方式为 {{ store.ltTransport }}：浏览器不播放视频，画面由 LiveTalking 输出到{{ transportTarget }}
            </template>
          </span>
        </el-col>
      </el-row>
    </el-card>

    <!-- 数字人画面 + 字幕（仅 webrtc 模式浏览器可播放） -->
    <div v-if="store.useWebrtc" style="margin-bottom: 20px">
      <AvatarPlayer ref="playerRef" />
    </div>

    <!-- 模拟弹幕测试 -->
    <el-card v-if="store.running" style="margin-bottom: 20px">
      <template #header>
        <span><el-icon><Tools /></el-icon> 弹幕测试</span>
      </template>
      <el-row :gutter="8" align="middle">
        <el-col :span="4">
          <el-select v-model="mockType" size="small" style="width: 100%">
            <el-option label="弹幕" value="danmaku" />
            <el-option label="礼物" value="gift" />
            <el-option label="关注" value="follow" />
          </el-select>
        </el-col>
        <el-col :span="3">
          <el-input v-model="mockSender" size="small" placeholder="发送者" />
        </el-col>
        <el-col :span="6">
          <el-input v-model="mockContent" size="small" placeholder="内容" @keyup.enter="sendMock" />
        </el-col>
        <el-col :span="2">
          <el-button size="small" type="primary" @click="sendMock" :loading="mockSending">发送</el-button>
        </el-col>
        <el-col :span="9">
          <el-button size="small" @click="quickMock('danmaku', '观众A', '主播好厉害！')">弹幕</el-button>
          <el-button size="small" @click="quickMock('danmaku', '观众B', '今天天气怎么样')">知识问答</el-button>
          <el-button size="small" @click="quickMock('gift', '大佬', '火箭 x1')" type="warning">礼物</el-button>
          <el-button size="small" @click="quickMock('follow', '新粉丝', '')" type="success">关注</el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-row :gutter="16">
      <!-- 弹幕流 -->
      <el-col :span="14">
        <LiveChat />
      </el-col>
      <!-- 队列状态 -->
      <el-col :span="10">
        <QueueStatus />
      </el-col>
    </el-row>

    <!-- 状态栏 -->
    <div style="margin-top: 16px; color: #909399; font-size: 13px">
      <el-tag :type="store.running ? 'success' : 'info'" size="small">
        {{ store.running ? '直播中' : '已停止' }}
      </el-tag>
      <span v-if="store.running" style="margin-left: 12px">
        房间: {{ store.roomId }} |
        <template v-if="store.useWebrtc">Session: {{ store.sessionId?.slice(0, 12) }}... |</template>
        <template v-else>输出: {{ store.ltTransport }} |</template>
        弹幕数: {{ store.danmakuCount }}
      </span>
      <el-tag v-if="speaking" type="warning" size="small" style="margin-left: 12px">
        数字人说话中
      </el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onActivated, watch } from 'vue'
import { useRoute, onBeforeRouteLeave } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useLivestreamStore } from '@/stores/livestream'
import { useQueueStore } from '@/stores/queue'
import { useVoicesStore } from '@/stores/voices'
import { getSettings, setTtsVoice } from '@/api/settings'
import LiveChat from '@/components/dashboard/LiveChat.vue'
import QueueStatus from '@/components/dashboard/QueueStatus.vue'
import AvatarPlayer from '@/components/dashboard/AvatarPlayer.vue'
import client from '@/api/client'
import type { OfferParams } from '@/types'

const route = useRoute()
const store = useLivestreamStore()
const queueStore = useQueueStore()
const voicesStore = useVoicesStore()
const playerRef = ref<InstanceType<typeof AvatarPlayer>>()
const roomId = ref('')
const platform = ref('douyin')
const connecting = ref(false)

/** B 站 / TikTok 多一个房间号（用户名）输入框，控件和提示列宽都受它影响 */
const needRoomId = computed(() => platform.value === 'bilibili' || platform.value === 'tiktok')

// ── TTS 音色选择 ──
// 是否启用 TTS 本地服务从系统配置读取；启用时在「开始直播」前多一个音色下拉框
const ttsEnabled = ref(false)
/** 选中的音色 id；null 表示用服务端默认音色 */
const selectedVoiceId = ref<number | null>(null)
/** 下拉框的值：'default' 或音色 id（用字符串哨兵，避免 el-select 把 null 当成未选择） */
const voiceChoice = ref<number | 'default'>('default')
const savingVoice = ref(false)

/** 提示文案列宽：24 减去平台(4)、房间号(4)、音色(4)、按钮(5) 占掉的列 */
const hintSpan = computed(
  () => 15 - (needRoomId.value ? 4 : 0) - (ttsEnabled.value ? 4 : 0)
)

async function loadTtsConfig() {
  try {
    const s = await getSettings()
    ttsEnabled.value = s.tts_enabled
    selectedVoiceId.value = s.tts_voice_id ?? null
    voiceChoice.value = selectedVoiceId.value ?? 'default'
  } catch {
    // error handled by interceptor
  }
  if (ttsEnabled.value) {
    try {
      await voicesStore.fetchAll()
    } catch {
      // 音色列表拉取失败不影响直播控制
    }
  }
}

async function handleVoiceChange(val: number | 'default') {
  const id = val === 'default' ? null : Number(val)
  savingVoice.value = true
  try {
    await setTtsVoice(id)
    selectedVoiceId.value = id
    ElMessage.success(id === null ? '已改用服务端默认音色' : '已切换音色，后续合成使用该音色')
  } catch {
    // 保存失败：回到服务端的真实值，避免界面与实际不一致
    await loadTtsConfig()
  } finally {
    savingVoice.value = false
  }
}

/** 形象管理 / 动作编排页「使用」跳转带来的预选参数，开始直播时随 offer 下发 */
const preset = ref<OfferParams>({})

watch(
  () => route.query,
  (q) => {
    const avatar = typeof q.avatar === 'string' ? q.avatar : ''
    preset.value = avatar
      ? {
          avatar,
          model: typeof q.model === 'string' ? q.model : undefined,
          multiavatar_config:
            typeof q.multiavatar_config === 'string' ? q.multiavatar_config : undefined,
        }
      : {}
  },
  { immediate: true }
)

/** 预选的 multiavatar_config 里可切换形象的个数，仅用于提示 */
const presetSwitchable = computed(() => {
  const raw = preset.value.multiavatar_config
  if (!raw) return 0
  try {
    const list = JSON.parse(raw)
    return Array.isArray(list) ? list.length : 0
  } catch {
    return 0
  }
})

function clearPreset() {
  preset.value = {}
}

const mockType = ref('danmaku')
const mockSender = ref('测试观众')
const mockContent = ref('主播好厉害！')
const mockSending = ref(false)

async function sendMock() {
  mockSending.value = true
  try {
    const form = new FormData()
    form.append('content', mockContent.value)
    form.append('sender', mockSender.value)
    form.append('msg_type', mockType.value)
    await client.post('/api/mock/danmaku', form)
  } catch {
    // error handled by interceptor
  } finally {
    mockSending.value = false
  }
}

async function quickMock(type: string, sender: string, content: string) {
  mockType.value = type
  mockSender.value = sender
  mockContent.value = content
  await sendMock()
}

const canStart = computed(() => !needRoomId.value || !!roomId.value)

/** 非 webrtc 模式下画面的去向，仅用于提示文案 */
const transportTarget = computed(() =>
  store.ltTransport === 'virtualcam' ? '虚拟摄像头' : '流媒体服务器'
)

/** webrtc 的说话状态来自前端 datachannel，其余来自后端 SSE 经 WS 的广播 */
const speaking = computed(() =>
  store.useWebrtc ? playerRef.value?.speaking === true : store.isSpeaking
)

// 视图被 keep-alive 缓存，用 onActivated 而非 onMounted，切回来时能拿到设置页刚改的地址
onActivated(() => {
  store.fetchStatus()
  store.fetchLtBaseUrl()
  loadTtsConfig()
})

async function handleStart() {
  connecting.value = true
  try {
    // webrtc：先直连 LiveTalking 建立 offer，拿到 sessionid 再交给后端驱动播放
    // 其他 transport：后端用 LiveTalking 预建的 session，播放结束走后端 SSE
    let sessionId = ''
    if (store.useWebrtc) {
      if (!playerRef.value) throw new Error('数字人播放器未就绪')
      sessionId = await playerRef.value.start(store.ltBaseUrl, preset.value)
    }
    await store.startLive(roomId.value, sessionId, platform.value)
    queueStore.startPolling()
    ElMessage.success('直播已启动')
  } catch (err: any) {
    // 播放器/axios 拦截器已提示自身错误，这里只兜底未提示的情况
    if (err?.message === '数字人播放器未就绪') ElMessage.error(err.message)
    playerRef.value?.stop()
  } finally {
    connecting.value = false
  }
}

async function handleStop() {
  try {
    await doStop()
    ElMessage.success('直播已停止')
  } catch {
    // error handled by interceptor
  }
}

/** 停止直播的公共逻辑：播放器、后端、队列轮询一起收尾 */
async function doStop() {
  playerRef.value?.stop()
  await store.stopLive()
  queueStore.stopPolling()
}

// 直播中切换页面时，先提示关闭直播；确认后自动停止并放行，取消则留在本页
onBeforeRouteLeave(async () => {
  if (!store.running) return true
  try {
    await ElMessageBox.confirm(
      '直播正在进行中，离开前请先关闭直播。是否停止直播并离开？',
      '请先关闭直播',
      { type: 'warning', confirmButtonText: '停止并离开', cancelButtonText: '取消' }
    )
  } catch {
    // 取消或点右上角关闭：留在本页
    return false
  }
  try {
    await doStop()
  } catch {
    // error handled by interceptor
  }
  return true
})
</script>
