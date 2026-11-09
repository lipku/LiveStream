<template>
  <section class="panel live-chat">
    <div class="panel-heading chat-head">
      <div>
        <h2>实时弹幕流</h2>
        <p>评论、礼物、关注与大模型回复</p>
      </div>
      <span class="status-pill" :class="store.running ? 'live' : 'draft'">
        <i />{{ store.running ? '接收中' : '未连接' }}
      </span>
    </div>

    <div ref="scrollRef" class="chat-body">
      <el-empty v-if="events.length === 0" description="暂无弹幕消息" :image-size="60" />
      <div
        v-for="(evt, i) in events"
        :key="i"
        class="chat-item"
        :class="{ 'chat-item--reply': evt.type === 'reply' }"
      >
        <span class="chat-tag" :class="`chat-tag--${evt.type}`">{{ tagLabel(evt.type) }}</span>
        <span class="chat-sender">{{ evt.sender }}</span>
        <span v-if="evt.type === 'reply' && evt.reply_to" class="chat-reply-to">@{{ evt.reply_to }}</span>
        <span class="chat-content">{{ evt.content }}</span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import { useLivestreamStore } from '@/stores/livestream'
import { wsClient } from '@/api/ws'
import type { DanmakuEvent } from '@/types'

const store = useLivestreamStore()
const events = ref<DanmakuEvent[]>([])
const scrollRef = ref<HTMLElement>()

function tagLabel(type: string): string {
  const map: Record<string, string> = {
    danmaku: '弹幕', gift: '礼物', follow: '关注', enter: '进入', reply: '回答',
  }
  return map[type] || type
}

function handleMessage(msg: any) {
  const evt: DanmakuEvent = {
    type: msg.type,
    platform: msg.platform || '',
    sender: msg.sender || '',
    content: msg.content || '',
    timestamp: msg.timestamp || Date.now(),
    reply_to: msg.reply_to || '',
  }
  events.value.push(evt)
  // Keep max 200 items
  if (events.value.length > 200) {
    events.value.splice(0, events.value.length - 200)
  }
  // Auto-scroll
  nextTick(() => {
    if (scrollRef.value) {
      scrollRef.value.scrollTop = scrollRef.value.scrollHeight
    }
  })
}

onMounted(() => {
  wsClient.on('danmaku', handleMessage)
  wsClient.on('gift', handleMessage)
  wsClient.on('follow', handleMessage)
  wsClient.on('enter', handleMessage)
  // 大模型对弹幕的回复，由后端在入队前广播
  wsClient.on('reply', handleMessage)
})

onUnmounted(() => {
  wsClient.off('danmaku', handleMessage)
  wsClient.off('gift', handleMessage)
  wsClient.off('follow', handleMessage)
  wsClient.off('enter', handleMessage)
  wsClient.off('reply', handleMessage)
})
</script>

<style scoped>
.live-chat {
  padding: 18px;
  display: flex;
  flex-direction: column;
}

.chat-head {
  margin-bottom: 12px;
}

.chat-body {
  height: 420px;
  overflow-y: auto;
  /* 内层滚动留一点负边距，滚动条不挤压内容 */
  margin: 0 -6px;
  padding: 0 6px;
}

.chat-item {
  padding: 7px 0;
  border-bottom: 1px solid var(--line);
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink);
  word-break: break-word;
}
.chat-item:last-child {
  border-bottom: none;
}

.chat-tag {
  display: inline-block;
  margin-right: 6px;
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 10px;
  font-weight: 600;
  color: var(--muted);
  background: var(--slate-soft);
  vertical-align: 1px;
}
.chat-tag--gift {
  color: var(--red);
  background: var(--red-soft);
}
.chat-tag--follow,
.chat-tag--reply {
  color: var(--green);
  background: var(--green-soft);
}

.chat-sender {
  margin-right: 6px;
  font-weight: 600;
  color: var(--blue-ink);
}
.chat-item--reply .chat-sender {
  color: var(--green);
}

.chat-reply-to {
  margin-right: 6px;
  color: var(--muted);
}

.chat-content {
  color: #3a465e;
}
</style>
