<template>
  <el-card class="avatar-player" :body-style="{ padding: '0' }">
    <div class="avatar-player__stage" :class="{ 'is-live': connected }">
      <audio ref="audioElement" autoplay />
      <video ref="videoElement" v-show="connected && !popoutOpen" autoplay playsinline />
      <template v-if="!connected">
        <!-- 已选形象时先拿它的缩略图垫场；取不到图（形象被删、引擎没起）就退回纯占位框 -->
        <img
          v-if="showThumb"
          class="avatar-player__thumb"
          :src="previewSrc"
          :alt="previewCaption"
          @error="thumbFailed = true"
        />
        <!-- 「数字人直播预览区」浮层未连接时一直显示：有图叠在图上，没图叠在网格上 -->
        <div class="avatar-player__placeholder" :class="{ 'is-overlay': showThumb }">
          <el-icon :size="30"><VideoCamera /></el-icon>
          <b>{{ starting ? '正在连接数字人…' : '数字人直播预览区' }}</b>
          <span>{{ starting ? '正在与 LiveTalking 建立 WebRTC 连接' : '点击「开始直播」后在此查看数字人实时画面' }}</span>
        </div>
        <p v-if="showThumb" class="avatar-player__caption">
          {{ starting ? '正在连接数字人…' : previewCaption }}
        </p>
      </template>
    </div>
    <div class="avatar-player__footer">
      <el-tag :type="connected ? 'success' : 'info'" size="small">
        {{ connected ? '已连接' : '未连接' }}
      </el-tag>
      <el-tag v-if="connected" :type="speaking ? 'warning' : 'info'" size="small">
        {{ speaking ? '说话中' : '待机' }}
      </el-tag>
      <div class="avatar-player__tools">
        <span v-if="sessionId" class="avatar-player__sid">
          Session: {{ sessionId.slice(0, 12) }}...
        </span>
        <el-button
          v-if="connected"
          class="avatar-player__popout"
          size="small"
          text
          title="在独立窗口按视频原始分辨率播放"
          @click="openPopout"
        >
          <el-icon><TopRight /></el-icon>
          <span>弹出预览</span>
        </el-button>
      </div>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { computed, ref, watch, onUnmounted } from 'vue'
import { TopRight, VideoCamera } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { postOffer } from '@/api/lt_service'
import type { LtServiceConfig } from '@/api/lt_service'
import { wsClient } from '@/api/ws'
import type { OfferParams } from '@/types'

const props = withDefaults(
  defineProps<{
    /** 未连接时垫场的缩略图地址，为空则显示原占位框 */
    previewSrc?: string
    /** 缩略图下方的说明文字 */
    previewCaption?: string
  }>(),
  { previewSrc: '', previewCaption: '' }
)

const videoElement = ref<HTMLVideoElement>()
const audioElement = ref<HTMLAudioElement>()

const connected = ref(false)
const starting = ref(false)
const speaking = ref(false)
const sessionId = ref('')

/** 缩略图加载失败（形象被删、引擎没起），退回占位框 */
const thumbFailed = ref(false)
const showThumb = computed(() => !!props.previewSrc && !thumbFailed.value)

// 换形象时重新给一次机会，否则 first failure 会把后面所有形象都拖成占位框
watch(
  () => props.previewSrc,
  () => {
    thumbFailed.value = false
  }
)

let pc: RTCPeerConnection | null = null
let dc: RTCDataChannel | null = null

// Firefox 在无 STUN 时只会收集 mDNS 主机候选（*.local），远程 LiveTalking 无法与
// 这些候选建立 ICE 配对，表现为「开始直播」后一直黑屏/未连接。配置 STUN 后
// 浏览器会额外得到公网 srflx 候选，才能与远程引擎打通。这里选用国内可用的 STUN。
const ICE_SERVERS: RTCIceServer[] = [
  {
    urls: [
      'stun:stun.miwifi.com:3478',
      'stun:stun.chat.bilibili.com:3478',
      'stun:stun.hitv.com:3478',
    ],
  },
]

function handleDataChannelMessage(evt: MessageEvent) {
  let data: any
  try {
    data = JSON.parse(evt.data)
  } catch {
    return
  }

  // 只用于驱动说话状态，字幕不上屏
  if (data.status === 'start') {
    speaking.value = true
  } else if (data.status === 'end') {
    speaking.value = false
    // 通知后端播放结束，触发队列下一条
    wsClient.send({ type: 'playback_ended' })
  }
}

/**
 * 等待 ICE 收集完成，确保 offer 里带上全部候选。
 * 带超时兜底：个别网络下 STUN 不可达时 Firefox 可能长时间停留在 gathering，
 * 不能让「开始直播」一直卡在「正在连接数字人...」。
 */
function waitIceGathering(pc: RTCPeerConnection, timeoutMs = 8000): Promise<void> {
  if (pc.iceGatheringState === 'complete') return Promise.resolve()
  return new Promise((resolve) => {
    let timer: ReturnType<typeof setTimeout> | null = null
    const finish = () => {
      pc.removeEventListener('icegatheringstatechange', check)
      if (timer) clearTimeout(timer)
      resolve()
    }
    const check = () => {
      if (pc.iceGatheringState === 'complete') finish()
    }
    pc.addEventListener('icegatheringstatechange', check)
    timer = setTimeout(finish, timeoutMs)
  })
}

async function negotiate(peer: RTCPeerConnection, config: LtServiceConfig, params?: OfferParams) {
  peer.addTransceiver('video', { direction: 'recvonly' })
  peer.addTransceiver('audio', { direction: 'recvonly' })

  const offer = await peer.createOffer()
  await peer.setLocalDescription(offer)
  await waitIceGathering(peer)

  const local = peer.localDescription!
  const res = await postOffer(config, { sdp: local.sdp, type: local.type, ...params })

  sessionId.value = res.sessionid
  await peer.setRemoteDescription({ sdp: res.sdp, type: res.type } as RTCSessionDescriptionInit)
}

/**
 * 发起 offer 建立连接，返回 offer 创建的 sessionid
 *
 * config 决定连本地引擎还是云服务（云服务带 x-token）；params 可指定本次会话
 * 使用的形象与多角色列表（形象管理 / 动作编排页「使用」时传入）。
 */
async function start(config: LtServiceConfig, params?: OfferParams): Promise<string> {
  if (pc) stop()

  starting.value = true
  try {
    const peer = new RTCPeerConnection({ iceServers: ICE_SERVERS })
    pc = peer

    peer.addEventListener('connectionstatechange', () => {
      const state = peer.connectionState
      if (state === 'connected') {
        connected.value = true
      } else if (['disconnected', 'failed', 'closed'].includes(state)) {
        connected.value = false
        speaking.value = false
      }
    })

    peer.addEventListener('track', (evt) => {
      if (evt.track.kind === 'video' && videoElement.value) {
        videoElement.value.srcObject = evt.streams[0]
      } else if (evt.track.kind === 'audio' && audioElement.value) {
        audioElement.value.srcObject = evt.streams[0]
      }
    })

    const channel = peer.createDataChannel('chat')
    dc = channel
    channel.addEventListener('open', () => console.log('[datachannel] open'))
    channel.addEventListener('close', () => console.log('[datachannel] close'))
    channel.addEventListener('message', handleDataChannelMessage)

    await negotiate(peer, config, params)
    return sessionId.value
  } catch (err: any) {
    ElMessage.error(err.message || '连接数字人失败')
    stop()
    throw err
  } finally {
    starting.value = false
  }
}

/** 独立预览窗口。关掉它就置空，重新开播时再按新流重建 */
const popout = ref<Window | null>(null)
/** 弹窗是否开着：开着时主窗口的视频隐藏，画面只留一份 */
const popoutOpen = ref(false)

function closePopout() {
  if (popout.value && !popout.value.closed) popout.value.close()
  popout.value = null
  popoutOpen.value = false
}

/** 在独立窗口里挂一个静音 video 共享同一路 MediaStream —— 画面不重复协商，
 *  声音仍由主窗口的 audio 播放，避免两路同时出声。 */
function renderPopout(win: Window, stream: MediaStream, width: number, height: number) {
  const doc = win.document
  doc.title = `数字人直播预览 · ${width}×${height}`

  const style = doc.createElement('style')
  style.textContent = `
    html, body { margin: 0; height: 100%; background: #080d1a; overflow: hidden; }
    body { display: flex; align-items: center; justify-content: center; }
    video { width: 100%; height: 100%; object-fit: contain; background: #080d1a; }
  `
  ;(doc.head || doc.documentElement).appendChild(style)

  const video = doc.createElement('video')
  video.autoplay = true
  video.playsInline = true
  video.muted = true
  video.srcObject = stream

  const root = doc.body || doc.documentElement
  root.append(video)
  video.play().catch(() => {})
}

/**
 * 弹出独立预览窗口。
 *
 * 窗口按流的 videoWidth/videoHeight 开 —— 那是物理像素，除以 devicePixelRatio
 * 得到 CSS 尺寸后按 1:1 原生分辨率显示；屏幕放不下时再等比缩小。
 * window.open 的尺寸含窗口边框，所以开窗后量一次边框把内容区补到原生像素。
 */
function openPopout() {
  const video = videoElement.value
  const stream = video?.srcObject as MediaStream | null
  if (!video || !stream) {
    ElMessage.warning('还没有可播放的画面')
    return
  }

  // 已经开过就聚焦，不重复开窗
  if (popout.value && !popout.value.closed) {
    popout.value.focus()
    return
  }

  // 首帧还没到时拿不到原始分辨率，开出来尺寸一定是错的
  const nativeW = video.videoWidth
  const nativeH = video.videoHeight
  if (!nativeW || !nativeH) {
    ElMessage.warning('画面还在加载，请稍候再试')
    return
  }

  // videoWidth/videoHeight 是物理像素；窗口尺寸用的是 CSS 像素，高 DPI 屏上
  // 除以 devicePixelRatio，才能做到「1 视频像素 = 1 屏幕像素」的原生分辨率显示。
  const dpr = window.devicePixelRatio || 1
  const contentW = nativeW / dpr
  const contentH = nativeH / dpr
  // 内容区还要能放进可用屏幕（CSS 像素），放不下再等比缩小
  const scale = Math.min(
    1,
    (screen.availWidth - 40) / contentW,
    (screen.availHeight - 40) / contentH
  )
  const winW = Math.round(contentW * scale)
  const winH = Math.round(contentH * scale)

  const win = window.open(
    '',
    'livetalking-preview',
    `width=${winW},height=${winH},menubar=no,toolbar=no,location=no,status=no,resizable=yes`
  )
  if (!win) {
    ElMessage.warning('独立窗口被拦截，请允许本站弹出窗口')
    return
  }
  popout.value = win
  popoutOpen.value = true

  // 用户手动关掉弹窗时同步回来，主窗口视频恢复显示
  win.addEventListener('beforeunload', () => {
    popoutOpen.value = false
    popout.value = null
  })

  try {
    renderPopout(win, stream, nativeW, nativeH)
  } catch {
    // file:// 打包环境下拿不到 about:blank 的 document
    closePopout()
    ElMessage.error('无法创建独立预览窗口')
    return
  }

  // 补上窗口边框，让内容区正好是原生分辨率
  const chromeW = win.outerWidth - win.innerWidth
  const chromeH = win.outerHeight - win.innerHeight
  if (chromeW >= 0 && chromeH >= 0) {
    win.resizeTo(winW + chromeW, winH + chromeH)
  }
  win.moveTo(
    Math.max(0, Math.round((screen.availWidth - win.outerWidth) / 2)),
    Math.max(0, Math.round((screen.availHeight - win.outerHeight) / 2))
  )
}

// 断线时独立窗口没有画面了，直接关掉，免得留个黑窗
watch(connected, (value) => {
  if (!value) closePopout()
})

function stop() {
  closePopout()
  dc?.close()
  dc = null

  const peer = pc
  pc = null
  // 稍等 datachannel 关闭消息发出再关连接
  setTimeout(() => peer?.close(), 300)

  connected.value = false
  speaking.value = false
  sessionId.value = ''
}

onUnmounted(() => {
  stop()
})

defineExpose({ start, stop, connected, speaking, sessionId })
</script>

<style scoped>
/* 卡片裁掉圆角外的溢色，舞台的深色底才能贴住 12px 圆角 */
.avatar-player {
  overflow: hidden;
}

/* 预览舞台：深色 16:9，底下垫一层网格 + 未连接提示，和原型的预览区一致。
   网格用背景图而不是 ::before —— 伪元素是绝对定位，绘制顺序在流内的 <video> 之后，
   会浮在画面上；背景图则永远在内容之下，视频一连上就自然盖住。 */
.avatar-player__stage {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  background-color: var(--stage);
  border-radius: 0;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* 网格是「还没画面」时的占位底纹，未连接时一直保留：
   缩略图按 contain 留出的四周空白正好透出网格，视觉上更完整 */
.avatar-player__stage:not(.is-live) {
  background-image: linear-gradient(rgba(255, 255, 255, 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.035) 1px, transparent 1px);
  background-size: 34px 34px;
}

.avatar-player__stage video {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

/* 缩略图：整幅可见（形象图横竖都有，contain 不会把脸裁掉）。
   绝对定位铺满舞台、不参与 flex 布局，浮层才能由 flex 稳稳居中。 */
.avatar-player__thumb {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  z-index: 0;
}

/* 说明文字压在图片底部，垫一层渐变保证任何底图上都读得清 */
.avatar-player__caption {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  margin: 0;
  padding: 26px 14px 10px;
  background: linear-gradient(transparent, rgba(8, 13, 26, 0.86));
  color: #e8edf7;
  font-size: 11px;
  text-align: center;
  z-index: 1;
}

.avatar-player__placeholder {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 26px;
  border-radius: var(--radius-lg);
  border: 1px solid rgba(255, 255, 255, 0.08);
  background: rgba(255, 255, 255, 0.03);
  color: #93a0bb;
  font-size: 12px;
  text-align: center;
}
.avatar-player__placeholder b {
  color: #e6ebf5;
  font-size: 13px;
  font-weight: 600;
}
.avatar-player__placeholder span {
  font-size: 11px;
  max-width: 300px;
  line-height: 1.6;
}

/* 叠在缩略图上时给浮层加一层实一点的底 + 毛玻璃，图上才读得清 */
.avatar-player__placeholder.is-overlay {
  background: rgba(8, 13, 26, 0.58);
  border-color: rgba(255, 255, 255, 0.16);
  backdrop-filter: blur(3px);
}

.avatar-player__footer {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-top: 1px solid var(--line);
  background: var(--surface);
}

/* 会话 ID 和弹出按钮一起靠右 */
.avatar-player__tools {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

.avatar-player__sid {
  font-size: 11px;
  color: var(--muted);
}

.avatar-player__popout {
  padding: 0 4px;
  font-size: 12px;
}
</style>
