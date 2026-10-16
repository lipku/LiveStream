<template>
  <el-card class="avatar-player" :body-style="{ padding: '0' }">
    <div class="avatar-player__stage" :class="{ 'is-live': connected }">
      <audio ref="audioElement" autoplay />
      <video ref="videoElement" v-show="connected" autoplay playsinline />
      <div v-if="!connected" class="avatar-player__placeholder">
        <el-icon :size="30"><VideoCamera /></el-icon>
        <b>{{ starting ? '正在连接数字人…' : '数字人直播预览区' }}</b>
        <span>{{ starting ? '正在与 LiveTalking 建立 WebRTC 连接' : '点击「开始直播」后在此查看数字人实时画面' }}</span>
      </div>
    </div>
    <div class="avatar-player__footer">
      <el-tag :type="connected ? 'success' : 'info'" size="small">
        {{ connected ? '已连接' : '未连接' }}
      </el-tag>
      <el-tag v-if="connected" :type="speaking ? 'warning' : 'info'" size="small">
        {{ speaking ? '说话中' : '待机' }}
      </el-tag>
      <span v-if="sessionId" class="avatar-player__sid">
        Session: {{ sessionId.slice(0, 12) }}...
      </span>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { ref, onUnmounted } from 'vue'
import { VideoCamera } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { postOffer } from '@/api/livetalking'
import { wsClient } from '@/api/ws'
import type { OfferParams } from '@/types'

const videoElement = ref<HTMLVideoElement>()
const audioElement = ref<HTMLAudioElement>()

const connected = ref(false)
const starting = ref(false)
const speaking = ref(false)
const sessionId = ref('')

let pc: RTCPeerConnection | null = null
let dc: RTCDataChannel | null = null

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

/** 等待 ICE 收集完成，确保 offer 里带上全部候选 */
function waitIceGathering(pc: RTCPeerConnection): Promise<void> {
  if (pc.iceGatheringState === 'complete') return Promise.resolve()
  return new Promise((resolve) => {
    const check = () => {
      if (pc.iceGatheringState === 'complete') {
        pc.removeEventListener('icegatheringstatechange', check)
        resolve()
      }
    }
    pc.addEventListener('icegatheringstatechange', check)
  })
}

async function negotiate(peer: RTCPeerConnection, baseUrl: string, params?: OfferParams) {
  peer.addTransceiver('video', { direction: 'recvonly' })
  peer.addTransceiver('audio', { direction: 'recvonly' })

  const offer = await peer.createOffer()
  await peer.setLocalDescription(offer)
  await waitIceGathering(peer)

  const local = peer.localDescription!
  const res = await postOffer(baseUrl, { sdp: local.sdp, type: local.type, ...params })

  sessionId.value = res.sessionid
  await peer.setRemoteDescription({ sdp: res.sdp, type: res.type } as RTCSessionDescriptionInit)
}

/**
 * 发起 offer 建立连接，返回 offer 创建的 sessionid
 *
 * params 可指定本次会话使用的形象（形象管理 / 动作编排页「使用」时传入）。
 */
async function start(baseUrl: string, params?: OfferParams): Promise<string> {
  if (pc) stop()

  starting.value = true
  try {
    const peer = new RTCPeerConnection()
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

    await negotiate(peer, baseUrl, params)
    return sessionId.value
  } catch (err: any) {
    ElMessage.error(err.message || '连接数字人失败')
    stop()
    throw err
  } finally {
    starting.value = false
  }
}

function stop() {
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

/* 网格只是「还没画面」时的占位底纹，连上后连同背景一起撤掉，
   视频按 contain 留出的黑边也不会透出网格 */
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

.avatar-player__placeholder {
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

.avatar-player__footer {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-top: 1px solid var(--line);
  background: var(--surface);
}

.avatar-player__sid {
  margin-left: auto;
  font-size: 11px;
  color: var(--muted);
}
</style>
