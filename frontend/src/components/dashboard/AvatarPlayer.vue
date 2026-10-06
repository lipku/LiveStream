<template>
  <el-card class="avatar-player" :body-style="{ padding: '0' }">
    <div class="avatar-player__stage">
      <audio ref="audioElement" autoplay />
      <video ref="videoElement" v-show="connected" autoplay playsinline />
      <div v-if="!connected" class="avatar-player__placeholder">
        <el-icon :size="42"><VideoCamera /></el-icon>
        <span>{{ starting ? '正在连接数字人...' : '未连接数字人' }}</span>
      </div>
      <div class="avatar-player__subtitle" ref="subtitleContainer"></div>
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

const videoElement = ref<HTMLVideoElement>()
const audioElement = ref<HTMLAudioElement>()
const subtitleContainer = ref<HTMLDivElement>()

const connected = ref(false)
const starting = ref(false)
const speaking = ref(false)
const sessionId = ref('')

let pc: RTCPeerConnection | null = null
let dc: RTCDataChannel | null = null

/** 每条 start 事件对应一句字幕 */
function displaySubtitle(from: 'user' | 'ai', text: string) {
  const container = subtitleContainer.value
  if (!container || !text) return

  const line = document.createElement('div')
  line.className = `avatar-player__msg avatar-player__msg--${from}`
  line.innerText = text
  container.appendChild(line)

  container.scrollTop = container.scrollHeight
  // 保留最近 6 条
  while (container.children.length > 6 && container.firstChild) {
    container.removeChild(container.firstChild)
  }
}

function handleDataChannelMessage(evt: MessageEvent) {
  let data: any
  try {
    data = JSON.parse(evt.data)
  } catch {
    return
  }

  if (data.status === 'start') {
    speaking.value = true
    displaySubtitle('ai', data.text || '')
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

async function negotiate(peer: RTCPeerConnection, baseUrl: string) {
  peer.addTransceiver('video', { direction: 'recvonly' })
  peer.addTransceiver('audio', { direction: 'recvonly' })

  const offer = await peer.createOffer()
  await peer.setLocalDescription(offer)
  await waitIceGathering(peer)

  const local = peer.localDescription!
  const res = await postOffer(baseUrl, { sdp: local.sdp, type: local.type })

  sessionId.value = res.sessionid
  await peer.setRemoteDescription({ sdp: res.sdp, type: res.type } as RTCSessionDescriptionInit)
}

/** 发起 offer 建立连接，返回 offer 创建的 sessionid */
async function start(baseUrl: string): Promise<string> {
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

    await negotiate(peer, baseUrl)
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
  if (subtitleContainer.value) {
    subtitleContainer.value.innerHTML = ''
  }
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

.avatar-player__subtitle {
  position: absolute;
  bottom: 16px;
  left: 50%;
  transform: translateX(-50%);
  width: 70%;
  max-height: 120px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
  pointer-events: none;
}

.avatar-player__subtitle::-webkit-scrollbar {
  display: none;
}

.avatar-player__msg {
  padding: 4px 12px;
  border-radius: 10px;
  font-size: 13px;
  line-height: 1.5;
  max-width: 90%;
  pointer-events: auto;
}

.avatar-player__msg--ai {
  align-self: flex-start;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
}

.avatar-player__msg--user {
  align-self: flex-end;
  background: rgba(64, 158, 255, 0.85);
  color: #fff;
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
