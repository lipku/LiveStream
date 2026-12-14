<template>
  <div>
    <PageTitle
      eyebrow="LIVE CONTROL ROOM"
      title="直播控制"
      description="选择形象、平台与音色，连接数字人画面，集中完成开播前配置与开播后的互动观察。"
    >
      <template #actions>
        <span class="status-pill" :class="store.running ? 'live' : 'draft'">
          <i />{{ store.running ? '直播中' : '未开播' }}
        </span>
      </template>
    </PageTitle>

    <div class="runtime-layout">
      <!-- ── 主列：开播配置 + 画面 + 弹幕测试 ── -->
      <div class="runtime-main">
        <section class="panel control-panel">
          <div class="panel-heading">
            <div>
              <h2>开播配置</h2>
              <p>形象、平台、音色与输出方式</p>
            </div>
            <span class="status-pill" :class="store.running ? 'live' : 'draft'">
              <i />{{ store.running ? '运行中' : '待开播' }}
            </span>
          </div>

          <div class="control-grid">
            <!-- 数字人形象 / 实时输入源 / 动作编排：共用一个下拉，开播前随 offer 下发 -->
            <div v-if="store.useWebrtc" class="field">
              <span class="field-label">数字人形象</span>
              <el-select
                v-model="avatarChoice"
                style="width: 100%"
                :disabled="store.running"
                :loading="avatarsStore.loading || multiavatarStore.loading"
              >
                <el-option label="服务端默认形象" value="default" />
                <!-- 实时输入源：画面来自摄像头而非预置形象，云服务端没有本地设备，只留本机摄像头 -->
                <el-option-group label="实时输入源">
                  <el-option label="本地摄像头（商用版）" :value="LOCAL_CAMERA_CHOICE">
                    <span class="option-row">
                      <span>本地摄像头</span>
                      <el-tag size="small" type="warning" effect="plain">商用版</el-tag>
                    </span>
                  </el-option>
                  <el-option
                    v-if="store.ltMode !== 'cloud'"
                    label="服务端摄像头（商用版）"
                    :value="SERVER_CAMERA_CHOICE"
                  >
                    <span class="option-row">
                      <span>服务端摄像头</span>
                      <el-tag size="small" type="warning" effect="plain">商用版</el-tag>
                    </span>
                  </el-option>
                </el-option-group>
                <el-option-group v-if="usableAvatars.length" label="形象">
                  <el-option
                    v-for="a in usableAvatars"
                    :key="a.avatar_id"
                    :label="a.name ? `${a.name}（${a.avatar_id}）` : a.avatar_id"
                    :value="`avatar:${a.avatar_id}`"
                  />
                </el-option-group>
                <el-option-group v-if="multiavatarStore.actions.length" label="动作编排（商用版）">
                  <el-option
                    v-for="act in multiavatarStore.actions"
                    :key="act.id"
                    :label="`${act.name} · ${act.multiavatar_config.length} 个可切换`"
                    :value="`action:${act.id}`"
                  />
                </el-option-group>
              </el-select>
            </div>

            <!-- 服务端摄像头：序号就是下发给引擎的 liveavatar 数字参数 -->
            <div v-if="isServerCamera" class="field field--index">
              <span class="field-label">摄像头序号</span>
              <el-input-number
                v-model="serverCameraIndex"
                :min="0"
                :step="1"
                :precision="0"
                :disabled="store.running"
                controls-position="right"
              />
            </div>

            <!-- 本地摄像头：采集分辨率/帧率由浏览器 getUserMedia 生效，不下发给服务端 -->
            <div v-if="isLocalCamera" class="field field--wide">
              <span class="field-label">采集分辨率 / 帧率（0 = 摄像头默认）</span>
              <div class="capture-row">
                <el-input-number
                  v-model="captureWidth"
                  :min="0"
                  :step="2"
                  :precision="0"
                  :disabled="store.running"
                  controls-position="right"
                  aria-label="采集宽度"
                />
                <span class="capture-sep">×</span>
                <el-input-number
                  v-model="captureHeight"
                  :min="0"
                  :step="2"
                  :precision="0"
                  :disabled="store.running"
                  controls-position="right"
                  aria-label="采集高度"
                />
                <el-input-number
                  v-model="captureFps"
                  :min="0"
                  :step="1"
                  :precision="0"
                  :disabled="store.running"
                  controls-position="right"
                  aria-label="采集帧率"
                />
                <span class="capture-sep">fps</span>
              </div>
            </div>

            <div class="field">
              <span class="field-label">直播平台</span>
              <el-select v-model="platform" :disabled="store.running" style="width: 100%">
                <el-option label="抖音" value="douyin" />
                <el-option label="视频号" value="wxlive" />
                <el-option label="B站" value="bilibili" />
                <el-option label="TikTok" value="tiktok" />
                <el-option label="淘宝" value="taobao" />
              </el-select>
            </div>

            <!-- 房间号（B 站需要）；TikTok 需要用户名 unique_id -->
            <div v-if="needRoomId" class="field">
              <span class="field-label">{{ platform === 'tiktok' ? 'TikTok 用户名' : '房间号' }}</span>
              <el-input
                v-model="roomId"
                :placeholder="platform === 'tiktok' ? '请输入用户名' : '请输入房间号'"
                :disabled="store.running"
              />
            </div>

            <!-- 音色（启用 TTS 本地服务时才显示；合成时用选中的音色） -->
            <div v-if="ttsEnabled" class="field">
              <span class="field-label">数字人音色</span>
              <el-select
                v-model="voiceChoice"
                placeholder="选择音色"
                style="width: 100%"
                :loading="voicesStore.loading"
                :disabled="savingVoice"
                @change="handleVoiceChange"
              >
                <el-option label="服务端默认音色" value="default" />
                <el-option v-for="v in voicesStore.voices" :key="v.id" :label="v.name" :value="v.id" />
              </el-select>
            </div>

            <!-- 云服务且未启用本地 TTS：文本由云端 TTS 合成，用豆包音色 -->
            <div v-if="store.ltMode === 'cloud' && !ttsEnabled" class="field">
              <span class="field-label">豆包音色</span>
              <el-select
                v-model="cloudVoice"
                filterable
                allow-create
                default-first-option
                placeholder="服务端默认音色"
                style="width: 100%"
              >
                <el-option label="服务端默认音色" :value="DEFAULT_VOICE" />
                <el-option-group v-for="g in DOUBAO_VOICE_GROUPS" :key="g.label" :label="g.label">
                  <el-option v-for="v in g.options" :key="v.value" :label="v.label" :value="v.value" />
                </el-option-group>
              </el-select>
            </div>

            <div class="field field--action">
              <span class="field-label">&nbsp;</span>
              <el-button
                v-if="!store.running"
                type="primary"
                style="width: 100%"
                :disabled="!canStart"
                :loading="connecting"
                @click="handleStart"
              >
                <el-icon><VideoPlay /></el-icon> 开始直播
              </el-button>
              <el-button v-else type="danger" style="width: 100%" @click="handleStop">
                <el-icon><VideoPause /></el-icon> 停止直播
              </el-button>
            </div>
          </div>

          <p class="control-hint">
            <template v-if="store.ltMode === 'cloud'">
              数字人视频由浏览器直连{{ store.serviceLabel }}建立 WebRTC 连接；云服务仅支持 WebRTC 输出
            </template>
            <template v-else-if="store.useWebrtc">
              数字人视频由本机直连 LiveTalking（{{ store.ltBaseUrl }}）建立 WebRTC 连接
            </template>
            <template v-else>
              输出方式为 {{ store.ltTransport }}：浏览器不播放视频，画面由 LiveTalking 输出到{{ transportTarget }}
            </template>
          </p>

          <p v-if="isLocalCamera" class="control-note">
            本地摄像头由浏览器采集后经 WebRTC 推给数字人服务，采集分辨率/帧率只在设备支持的档位内生效；
            首次开播浏览器会询问摄像头权限（需 HTTPS 或 localhost 访问）。
          </p>
          <p v-else-if="isServerCamera" class="control-note">
            画面取自数字人服务所在服务器上的摄像头，序号 0 通常是默认设备；
          </p>
        </section>

        <!-- 数字人画面 + 字幕（仅 webrtc 模式浏览器可播放） -->
        <AvatarPlayer
          v-if="store.useWebrtc"
          ref="playerRef"
          :preview-src="previewThumbUrl"
          :preview-caption="previewCaption"
        />

        <!-- 模拟弹幕测试 -->
        <section v-if="store.running" class="panel mock-panel">
          <div class="panel-heading">
            <div>
              <h2>弹幕测试</h2>
              <p>向当前直播间注入一条模拟互动事件</p>
            </div>
          </div>
          <div class="mock-grid">
            <el-select v-model="mockType" style="width: 100%">
              <el-option label="弹幕" value="danmaku" />
              <el-option label="礼物" value="gift" />
              <el-option label="关注" value="follow" />
            </el-select>
            <el-input v-model="mockSender" placeholder="发送者" />
            <el-input v-model="mockContent" placeholder="内容" @keyup.enter="sendMock" />
            <el-button type="primary" :loading="mockSending" @click="sendMock">发送</el-button>
          </div>
          <div class="mock-quick">
            <span class="quick-label">快捷：</span>
            <el-button size="small" @click="quickMock('danmaku', '观众A', '主播好厉害！')">弹幕</el-button>
            <el-button size="small" @click="quickMock('danmaku', '观众B', '今天天气怎么样')">知识问答</el-button>
            <el-button size="small" type="warning" @click="quickMock('gift', '大佬', '火箭 x1')">礼物</el-button>
            <el-button size="small" type="success" @click="quickMock('follow', '新粉丝', '')">关注</el-button>
          </div>
        </section>

        <!-- 运行状态条 -->
        <div class="status-strip">
          <span class="status-pill" :class="store.running ? 'live' : 'draft'">
            <i />{{ store.running ? '直播中' : '已停止' }}
          </span>
          <span v-if="store.running" class="status-detail">
            房间 {{ store.roomId }}
            <template v-if="store.useWebrtc"> · Session {{ store.sessionId?.slice(0, 12) }}…</template>
            <template v-else> · 输出 {{ store.ltTransport }}</template>
            · 弹幕数 {{ store.danmakuCount }}
          </span>
          <span v-if="speaking" class="status-pill scheduled"><i />数字人说话中</span>
        </div>
      </div>

      <!-- ── 侧列：弹幕流 + 播放队列 ── -->
      <aside class="runtime-side">
        <LiveChat />
        <QueueStatus />
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onActivated, watch } from 'vue'
import { useRoute, onBeforeRouteLeave, type LocationQuery } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useLivestreamStore } from '@/stores/livestream'
import { useQueueStore } from '@/stores/queue'
import { useVoicesStore } from '@/stores/voices'
import { useAvatarsStore } from '@/stores/avatars'
import { useMultiavatarStore } from '@/stores/multiavatar'
import { getSettings, setTtsVoice } from '@/api/settings'
import { DOUBAO_VOICE_GROUPS, DEFAULT_VOICE } from '@/constants/doubaoVoices'
import { avatarThumbUrl } from '@/api/lt_service'
import PageTitle from '@/components/layout/PageTitle.vue'
import LiveChat from '@/components/dashboard/LiveChat.vue'
import QueueStatus from '@/components/dashboard/QueueStatus.vue'
import AvatarPlayer from '@/components/dashboard/AvatarPlayer.vue'
import client from '@/api/client'
import type { LocalCameraCapture, OfferParams } from '@/types'

const route = useRoute()
const store = useLivestreamStore()
const queueStore = useQueueStore()
const voicesStore = useVoicesStore()
const avatarsStore = useAvatarsStore()
const multiavatarStore = useMultiavatarStore()
const playerRef = ref<InstanceType<typeof AvatarPlayer>>()
const roomId = ref('')
const platform = ref('douyin')
const connecting = ref(false)

/** B 站 / TikTok 多一个房间号（用户名）输入框 */
const needRoomId = computed(() => platform.value === 'bilibili' || platform.value === 'tiktok')

// ── TTS 音色选择 ──
// 是否启用 TTS 本地服务从系统配置读取；启用时在「开始直播」前多一个音色下拉框
const ttsEnabled = ref(false)
/** 选中的音色 id；null 表示用服务端默认音色 */
const selectedVoiceId = ref<number | null>(null)
/** 下拉框的值：'default' 或音色 id（用字符串哨兵，避免 el-select 把 null 当成未选择） */
const voiceChoice = ref<number | 'default'>('default')
/** 云服务且未启用本地 TTS 时使用的豆包音色 ID（仅本次选择，不持久化） */
const cloudVoice = ref<string>(DEFAULT_VOICE)
const savingVoice = ref(false)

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

// ── 数字人形象 / 实时输入源 / 动作编排 ────────────────────────
// 单形象、实时输入源和动作编排共用一个下拉，值编码成字符串：
// 'default' | 'camera:local' | 'camera:server' | 'avatar:<id>' | 'action:<id>'
const DEFAULT_CHOICE = 'default'
/** 本地摄像头：引擎侧 liveavatar = 'rtcrecv'，画面由浏览器采集推流 */
const LOCAL_CAMERA_CHOICE = 'camera:local'
/** 服务端摄像头：引擎侧 liveavatar = 摄像头序号（云服务端没有本地设备，故仅本机引擎提供） */
const SERVER_CAMERA_CHOICE = 'camera:server'
const avatarChoice = ref<string>(DEFAULT_CHOICE)
/** query 里带来的 model，作为形象列表没拉到时的兜底（否则 offer 会少一个参数） */
const routeModel = ref('')

/** 服务端摄像头序号，即下发的 liveavatar 数字参数 */
const serverCameraIndex = ref(0)
/** 本地摄像头采集参数：0 表示该维度不限制，交给摄像头默认档位 */
const captureWidth = ref(1280)
const captureHeight = ref(720)
const captureFps = ref(25)

const isLocalCamera = computed(() => avatarChoice.value === LOCAL_CAMERA_CHOICE)
const isServerCamera = computed(() => avatarChoice.value === SERVER_CAMERA_CHOICE)

/** 本地摄像头采集参数，随 offer 之外的第三个入参交给播放器（服务端不用这些值） */
const localCapture = computed<LocalCameraCapture>(() => ({
  width: captureWidth.value || 0,
  height: captureHeight.value || 0,
  fps: captureFps.value || 0,
}))

/** 生成中（pending/running）的形象还起不了会话，判断和形象管理页的 canUse 一致 */
const usableAvatars = computed(() =>
  avatarsStore.avatars.filter((a) => a.status !== 'pending' && a.status !== 'running')
)

/** 下拉选择推导出的 offer 参数；只在 WebRTC 模式下随 offer 下发给 LiveTalking */
const offerPreset = computed<OfferParams>(() => {
  let preset: OfferParams = {}
  if (isLocalCamera.value) {
    // rtcrecv：浏览器推流，服务端按每帧裁脸驱动，不加载预置形象
    preset = { liveavatar: 'rtcrecv' }
  } else if (isServerCamera.value) {
    // 服务端自己采集：数字即摄像头序号（0 通常是默认设备）
    preset = { liveavatar: Math.max(0, serverCameraIndex.value || 0) }
  } else if (avatarChoice.value.startsWith('action:')) {
    const id = Number(avatarChoice.value.slice('action:'.length))
    const action = multiavatarStore.actions.find((a) => a.id === id)
    if (action) {
      const model = avatarsStore.modelTypeOf(action.avatar_id) || routeModel.value
      preset = {
        avatar: action.avatar_id,
        ...(model ? { model } : {}),
        ...(action.multiavatar_config.length
          ? { multiavatar_config: JSON.stringify(action.multiavatar_config) }
          : {}),
      }
    }
  } else if (avatarChoice.value.startsWith('avatar:')) {
    const avatarId = avatarChoice.value.slice('avatar:'.length)
    const model = avatarsStore.modelTypeOf(avatarId) || routeModel.value
    preset = { avatar: avatarId, ...(model ? { model } : {}) }
  }

  // 云服务且未启用本地 TTS：文本由云端合成，指定豆包音色
  if (
    store.ltMode === 'cloud' &&
    !ttsEnabled.value &&
    cloudVoice.value &&
    cloudVoice.value !== DEFAULT_VOICE
  ) {
    preset = { ...preset, tts: 'doubao', refaudio: cloudVoice.value }
  }
  return preset
})

/** 当前选择对应的形象 id：动作编排取它的待机形象 */
const previewAvatarId = computed(() => {
  const v = avatarChoice.value
  if (v.startsWith('action:')) {
    const id = Number(v.slice('action:'.length))
    return multiavatarStore.actions.find((a) => a.id === id)?.avatar_id ?? ''
  }
  return v.startsWith('avatar:') ? v.slice('avatar:'.length) : ''
})

/** 预览区垫场用的缩略图；没选具体形象时为空（地址规则按模式收敛在 avatarThumbUrl） */
const previewThumbUrl = computed(() => {
  if (!previewAvatarId.value) return ''
  const a = avatarsStore.avatars.find((x) => x.avatar_id === previewAvatarId.value)
  return a ? avatarThumbUrl(store.serviceConfig, a) : ''
})

/** 缩略图下方的说明文字 */
const previewCaption = computed(() => {
  const v = avatarChoice.value
  if (v === LOCAL_CAMERA_CHOICE) return '预选实时源 · 本地摄像头（浏览器采集）'
  if (v === SERVER_CAMERA_CHOICE) return `预选实时源 · 服务端摄像头 #${serverCameraIndex.value || 0}`
  if (v.startsWith('action:')) {
    const id = Number(v.slice('action:'.length))
    const action = multiavatarStore.actions.find((a) => a.id === id)
    return action ? `预选动作编排 · ${action.name}` : ''
  }
  if (v.startsWith('avatar:')) {
    const id = previewAvatarId.value
    return `预选形象 · ${avatarsStore.nameOf(id) || id}`
  }
  return ''
})

/**
 * 把「形象管理 / 动作编排」页「使用」跳转带来的 query 预填进下拉。
 *
 * 动作编排按 multiavatar_config 反查：两个页面的 JSON 同源，字符串必然一致；
 * 反查不到时退化成只预选待机形象，而不是把用户挡在「已选但看不到」的状态里。
 */
function applyRouteQuery(q: LocationQuery) {
  const avatar = typeof q.avatar === 'string' ? q.avatar : ''
  if (!avatar) return

  routeModel.value = typeof q.model === 'string' ? q.model : ''
  const config = typeof q.multiavatar_config === 'string' ? q.multiavatar_config : ''
  if (config) {
    const hit = multiavatarStore.actions.find(
      (a) => JSON.stringify(a.multiavatar_config) === config
    )
    if (hit) {
      avatarChoice.value = `action:${hit.id}`
      return
    }
  }

  // 形象不在可选项里（已被删、或列表没拉起来）就不预选：
  // el-select 找不到匹配项时会把内部编码原样显示出来，宁可退回默认并说清楚
  if (usableAvatars.value.some((a) => a.avatar_id === avatar)) {
    avatarChoice.value = `avatar:${avatar}`
  } else {
    avatarChoice.value = DEFAULT_CHOICE
    ElMessage.warning(`形象 ${avatar} 不在可用列表中，请重新选择`)
  }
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

// 视图被 keep-alive 缓存，用 onActivated 而非 onMounted，切回来时能拿到设置页刚改的配置
onActivated(async () => {
  store.fetchStatus()
  // 要等服务配置回来才知道模式与输出方式，useWebrtc 才准
  await store.fetchLtConfig()
  loadTtsConfig()

  // 云服务端没有本地摄像头设备，设置页切到云服务后这个选项已不在列表里，
  // 留着会让 el-select 把内部编码原样显示出来，这里退回默认并说清楚
  if (store.ltMode === 'cloud' && isServerCamera.value) {
    avatarChoice.value = DEFAULT_CHOICE
    ElMessage.warning('云服务模式不支持服务端摄像头，已切回服务端默认形象')
  }

  // 形象 / 动作编排下拉的数据源；非 WebRTC 时下拉隐藏，不用白拉
  if (store.useWebrtc) {
    await Promise.allSettled([avatarsStore.fetchAll(), multiavatarStore.fetchAll()])
    applyRouteQuery(route.query)
  }
})

// 已经停在直播页时，再从形象管理 / 动作编排点「使用」也会换 query，这里跟上
watch(() => route.query, applyRouteQuery)

/** 当前选择对应会话的多角色列表：与 offer 的 multiavatar_config 是同一份数据 */
const selectedMultiavatar = computed(() => {
  const v = avatarChoice.value
  if (!v.startsWith('action:')) return []
  const id = Number(v.slice('action:'.length))
  return multiavatarStore.actions.find((a) => a.id === id)?.multiavatar_config ?? []
})

async function handleStart() {
  const cfg = store.serviceConfig
  if (cfg.mode === 'cloud' && (!cfg.baseUrl || !cfg.token)) {
    ElMessage.warning('请先在系统配置里填写云服务地址与 Token')
    return
  }

  connecting.value = true
  try {
    // 两种模式都是前端直连发 offer：
    //   本地引擎 —— /offer
    //   云服务   —— /stream/offer（带 x-token）
    // 其他 transport（仅本地）由后端用预建的 session 驱动，播放结束走后端 SSE
    let sessionId = ''
    if (store.useWebrtc) {
      if (!playerRef.value) throw new Error('数字人播放器未就绪')
      // 本地摄像头时第三个参数决定浏览器侧的采集分辨率/帧率（其余实时源忽略）
      sessionId = await playerRef.value.start(cfg, offerPreset.value, localCapture.value)
    }
    // 多角色列表随开播请求交给后端（与 offer 参数同源），用于 LLM 角色路由
    await store.startLive(roomId.value, sessionId, platform.value, selectedMultiavatar.value)
    queueStore.startPolling()
    ElMessage.success('直播已启动，点右侧队列面板「开始播放」后开始说第一条话术')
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

<style scoped>
.runtime-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 380px;
  gap: 14px;
  align-items: start;
}

.runtime-main,
.runtime-side {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

/* ── 开播配置 ── */
.control-panel {
  padding: 18px;
}

.control-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 12px;
  align-items: end;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}
.field-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
}
.field--action {
  min-width: 140px;
}
/* 采集参数一行放不下（宽/高/帧率三个输入框），让它占两列 */
.field--wide {
  grid-column: span 2;
}
/* 序号只有个位数，输入框不用占满整列 */
.field--index :deep(.el-input-number) {
  width: 108px;
}

/* 下拉选项里的「名称 + 商用版」一行排开 */
.option-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.capture-row {
  display: flex;
  align-items: center;
  gap: 4px;
}
.capture-row :deep(.el-input-number) {
  width: 100px;
}
.capture-sep {
  font-size: 11px;
  color: var(--muted);
}

.control-hint {
  margin: 14px 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--line);
  font-size: 11px;
  color: var(--muted);
  line-height: 1.6;
}
/* 实时输入源的补充说明：接在上一条提示后面，不再画分隔线 */
.control-note {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.6;
}

/* ── 弹幕测试 ── */
/* 与开播配置面板同样的内边距，四周留白对齐 */
.mock-panel {
  padding: 18px;
}
.mock-grid {
  display: grid;
  grid-template-columns: 110px 140px minmax(0, 1fr) 80px;
  gap: 12px;
}
.mock-quick {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}
/* 间距交给 flex gap，去掉 el-button 的默认相邻外边距 */
.mock-quick .el-button + .el-button {
  margin-left: 0;
}
.quick-label {
  font-size: 11px;
  color: var(--muted);
}

/* ── 运行状态条 ── */
.status-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 2px 2px 0;
}
.status-detail {
  font-size: 11px;
  color: var(--muted);
}

@media (max-width: 1280px) {
  .runtime-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
