<template>
  <el-card class="avatar-player" :body-style="{ padding: '0' }">
    <div class="avatar-player__stage">
      <audio ref="audioElement" autoplay />
      <video ref="videoElement" v-show="connected" autoplay playsinline />
      <div v-if="!connected" class="avatar-player__placeholder">
        <el-icon :size="42"><VideoCamera /></el-icon>
        <span>{{ starting ? '正在连接数字人...' : '未连接数字人' }}</span>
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
.avatar-player__stage {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  background: #000;
  border-radius: 4px 4px 0 0;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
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
  gap: 10px;
  color: #909399;
  font-size: 13px;
}

.avatar-player__footer {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-top: 1px solid #ebeef5;
}

.avatar-player__sid {
  margin-left: auto;
  font-size: 12px;
  color: #909399;
}
</style>
