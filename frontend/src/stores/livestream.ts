import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  getLivestreamStatus,
  startLivestream as apiStart,
  stopLivestream as apiStop,
  getLivetalkingSessions,
  pauseQueue as apiPauseQueue,
  resumeQueue as apiResumeQueue,
} from '@/api/livestream'
import { getSettings, type AppSettingsData } from '@/api/settings'
import type { LtServiceConfig } from '@/api/lt_service'
import type { LivetalkingSession, MultiavatarItem } from '@/types'
import { wsClient } from '@/api/ws'

export const useLivestreamStore = defineStore('livestream', () => {
  const running = ref(false)
  const roomId = ref('')
  const sessionId = ref('')
  const danmakuCount = ref(0)
  const isSpeaking = ref(false)
  /** 播放队列是否暂停：开播后默认暂停，点「继续/开始播放」才出队 */
  const queuePaused = ref(false)
  /** 数字人服务模式：local 本地引擎 / cloud 云服务 */
  const ltMode = ref<'local' | 'cloud'>('local')
  const ltBaseUrl = ref('http://127.0.0.1:8010')
  /** 云服务 API 根地址与 Token */
  const cloudBaseUrl = ref('')
  const cloudToken = ref('')
  /** LiveTalking 输出方式，webrtc 时前端才直连播放（云服务恒为 webrtc） */
  const ltTransport = ref('webrtc')
  const ltSessions = ref<LivetalkingSession[]>([])
  const fetchingSessions = ref(false)

  /** 前端是否需要自己发 offer 播放视频（云服务仅 webrtc） */
  const useWebrtc = computed(() => ltMode.value === 'cloud' || ltTransport.value === 'webrtc')

  /** 数字人服务连接配置：形象管理/动作编排/offer 都从这里取地址与鉴权 */
  const serviceConfig = computed<LtServiceConfig>(() => ({
    mode: ltMode.value,
    baseUrl: ltMode.value === 'cloud' ? cloudBaseUrl.value : ltBaseUrl.value,
    token: ltMode.value === 'cloud' ? cloudToken.value : '',
  }))

  /** 当前服务的人类可读地址，用于界面提示 */
  const serviceLabel = computed(() =>
    ltMode.value === 'cloud' ? `云服务 · ${cloudBaseUrl.value || '未配置'}` : `LiveTalking · ${ltBaseUrl.value}`
  )

  async function fetchStatus() {
    try {
      const status = await getLivestreamStatus()
      running.value = status.running
      roomId.value = status.room_id
      sessionId.value = status.session_id
      danmakuCount.value = status.danmaku_count
      isSpeaking.value = status.is_speaking
      queuePaused.value = status.queue_paused
    } catch {
      // ignore
    }
  }

  /**
   * 写入数字人服务配置。
   * 设置页保存后直接调用：视图被 keep-alive 缓存时不会重新挂载，
   * 只靠 fetchLtConfig 的话其他页面会一直用旧地址，直到刷新整个页面。
   */
  function setLtConfig(settings: Partial<AppSettingsData>) {
    if (settings.livetalking_mode) ltMode.value = settings.livetalking_mode
    if (settings.livetalking_base_url) ltBaseUrl.value = settings.livetalking_base_url
    if (settings.livetalking_transport) ltTransport.value = settings.livetalking_transport
    if (settings.cloud_base_url !== undefined) cloudBaseUrl.value = settings.cloud_base_url
    if (settings.cloud_token !== undefined) cloudToken.value = settings.cloud_token
  }

  /** 数字人服务配置来自后端（webrtc 时前端需直连它发起 offer） */
  async function fetchLtConfig() {
    try {
      const settings = await getSettings()
      setLtConfig(settings)
    } catch {
      // ignore，保留默认值
    }
  }

  async function fetchSessions() {
    fetchingSessions.value = true
    try {
      const result = await getLivetalkingSessions()
      ltSessions.value = result.sessions || []
    } catch {
      ltSessions.value = []
    } finally {
      fetchingSessions.value = false
    }
  }

  /**
   * @param multiavatar 本次会话的多角色列表（与 offer 的 multiavatar_config 同一份数据），
   *                    后端据此做随机形象与 LLM 角色路由
   */
  async function startLive(
    rid: string,
    sid: string,
    platform: string = 'bilibili',
    multiavatar: MultiavatarItem[] = []
  ) {
    await apiStart(rid, sid, platform, multiavatar)
    running.value = true
    roomId.value = rid
    sessionId.value = sid
    danmakuCount.value = 0
    isSpeaking.value = false
    // 开播后默认暂停：等用户点「继续/开始播放」才出队
    queuePaused.value = true
  }

  async function stopLive() {
    await apiStop()
    running.value = false
    isSpeaking.value = false
    queuePaused.value = false
  }

  /** 暂停队列：当前这条播完后停住，直到点击继续 */
  async function pauseQueue() {
    await apiPauseQueue()
    queuePaused.value = true
  }

  /** 继续队列：立即接着播下一条（开播后的首次点击即开始播放） */
  async function resumeQueue() {
    await apiResumeQueue()
    queuePaused.value = false
  }

  // Listen to WebSocket status events
  wsClient.on('status_change', (msg) => {
    running.value = msg.running
    if (msg.room_id) roomId.value = msg.room_id
    if (!msg.running) queuePaused.value = false
  })

  // 暂停/继续后后端广播，多个页面/窗口一起同步
  wsClient.on('queue_paused', (msg) => {
    queuePaused.value = !!msg.paused
  })

  wsClient.on('danmaku', () => { danmakuCount.value++ })
  wsClient.on('gift', () => { danmakuCount.value++ })

  // 非 webrtc 模式前端拿不到 datachannel，说话状态由后端 WS 广播驱动
  wsClient.on('playback_started', () => { isSpeaking.value = true })
  wsClient.on('playback_ended', () => { isSpeaking.value = false })

  // 这条内容没送出去、已被后端跳过，得让操作的人看见
  wsClient.on('playback_failed', (msg) => {
    const title = msg.title ? `「${msg.title}」` : ''
    ElMessage.error(`内容发送失败，已跳过${title}：${msg.message || '未知错误'}`)
  })

  return {
    running, roomId, sessionId, danmakuCount, isSpeaking, queuePaused,
    ltMode, ltBaseUrl, cloudBaseUrl, cloudToken, ltTransport,
    useWebrtc, serviceConfig, serviceLabel, ltSessions, fetchingSessions,
    fetchStatus, fetchLtConfig, setLtConfig, fetchSessions,
    startLive, stopLive, pauseQueue, resumeQueue,
  }
})
