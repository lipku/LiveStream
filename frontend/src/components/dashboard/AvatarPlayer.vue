<template>
  <el-card class="avatar-player" :body-style="{ padding: '0' }">
    <div class="avatar-player__stage" :class="{ 'is-live': connected }">
      <audio ref="audioElement" autoplay />
      <video ref="videoElement" v-show="connected" autoplay playsinline muted controls/>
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
          <!-- 实时输入源（摄像头）没有预置形象图可垫场，把选择写在占位框里 -->
          <span v-if="previewCaption && !showThumb" class="avatar-player__source">{{ previewCaption }}</span>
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
      </div>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { computed, ref, watch, onUnmounted } from 'vue'
import { VideoCamera } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { postOffer } from '@/api/lt_service'
import type { LtServiceConfig } from '@/api/lt_service'
import { wsClient } from '@/api/ws'
import type { LocalCameraCapture, OfferParams } from '@/types'

/** 实时输入源取值：用浏览器本地摄像头推流（服务端 rtcrecv 分支） */
const LOCAL_CAMERA_SOURCE = 'rtcrecv'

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
/** 本地摄像头流：停播时必须逐条 stop()，只关 pc 不会释放摄像头硬件 */
let localStream: MediaStream | null = null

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

/**
 * 采集约束：0 的维度不写进约束（交给摄像头默认档位）。
 *
 * 尺寸用 ideal 而不是 exact —— 摄像头只支持固定档位，exact 会让整条约束失败；
 * 实际生效值由 getSettings() 回读校验。
 */
function captureConstraints(capture?: LocalCameraCapture): MediaTrackConstraints {
  const video: MediaTrackConstraints = {}
  if (capture?.width) video.width = { ideal: capture.width }
  if (capture?.height) video.height = { ideal: capture.height }
  if (capture?.fps) video.frameRate = { ideal: capture.fps, max: capture.fps }
  return video
}

/**
 * 取本地摄像头画面（仅视频，音频始终由服务端下发）。
 *
 * 需要安全上下文：非 HTTPS 且非 localhost 时浏览器不提供 getUserMedia。
 */
async function acquireLocalCamera(capture?: LocalCameraCapture): Promise<MediaStreamTrack> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error('当前浏览器不支持摄像头采集，请用 HTTPS（或 localhost）访问')
  }

  let stream: MediaStream
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: captureConstraints(capture),
    })
  } catch (err: any) {
    const name = err?.name || ''
    if (name === 'NotAllowedError' || name === 'SecurityError') {
      throw new Error('摄像头权限被拒绝，请在浏览器地址栏允许摄像头后重试')
    }
    if (name === 'NotFoundError' || name === 'OverconstrainedError') {
      throw new Error('未找到可用的摄像头设备，请检查设备连接')
    }
    throw new Error(`无法获取摄像头画面：${err?.message || err}`)
  }

  localStream = stream
  const track = stream.getVideoTracks()[0]
  if (!track) {
    stopLocalCamera()
    throw new Error('摄像头未提供视频轨道')
  }

  // 设备只支持固定档位时会静默改写请求值，回读一次把差异说清楚
  const applied = track.getSettings()
  const askedW = capture?.width || 0
  const askedH = capture?.height || 0
  const mismatch =
    (askedW > 0 && applied.width !== askedW) || (askedH > 0 && applied.height !== askedH)
  if (mismatch && applied.width && applied.height) {
    const asked = `${askedW > 0 ? askedW : '不限'}×${askedH > 0 ? askedH : '不限'}`
    ElMessage.warning(
      `摄像头实际按 ${applied.width}×${applied.height} 采集（请求 ${asked}），设备不支持所请求的分辨率`
    )
  }
  return track
}

function stopLocalCamera() {
  if (!localStream) return
  localStream.getTracks().forEach((track) => track.stop())
  localStream = null
}

async function negotiate(peer: RTCPeerConnection, config: LtServiceConfig, params?: OfferParams) {
  // 本地摄像头：视频轨已由 addTrack 加进来（sendrecv），不能再补一条 recvonly 的视频 m 线，
  // 否则轨道顺序与服务端不符。其余实时源仍只收画面。
  if (params?.liveavatar !== LOCAL_CAMERA_SOURCE) {
    peer.addTransceiver('video', { direction: 'recvonly' })
  }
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
 * 使用的形象与多角色列表（形象管理 / 动作编排页「使用」时传入），以及实时输入源
 * （liveavatar）；capture 只在使用本地摄像头时生效，决定浏览器侧的采集分辨率/帧率。
 */
async function start(
  config: LtServiceConfig,
  params?: OfferParams,
  capture?: LocalCameraCapture
): Promise<string> {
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

    // 本地摄像头：先把摄像头轨加进连接再协商，视频 m 线才是 sendrecv
    // （浏览器授权弹窗会让人等上几秒，期间用户可能已经点了停止）
    if (params?.liveavatar === LOCAL_CAMERA_SOURCE) {
      const track = await acquireLocalCamera(capture)
      if (pc !== peer) {
        stopLocalCamera()
        throw new Error('已取消直播')
      }
      peer.addTrack(track, localStream!)
    }

    await negotiate(peer, config, params)
    return sessionId.value
  } catch (err: any) {
    // 「已取消直播」是用户主动停止，不该再弹错误
    if (err?.message !== '已取消直播') ElMessage.error(err.message || '连接数字人失败')
    stop()
    throw err
  } finally {
    starting.value = false
  }
}

function stop() {
  stopLocalCamera()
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

/* 已选实时输入源时的说明，比上面那句占位提示亮一点以示区分 */
.avatar-player__source {
  color: #c3cddf;
  font-weight: 600;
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

/* 会话 ID 靠右（与左侧的连接/说话状态标签分开） */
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
</style>
