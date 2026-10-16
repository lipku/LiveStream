<template>
  <section class="panel queue-panel">
    <div class="panel-heading">
      <div>
        <h2>播放队列</h2>
        <p>高优 {{ queue.highItems.length }} · 低优 {{ queue.lowItems.length }}</p>
      </div>
    </div>

    <!-- 正在播放 -->
    <div v-if="queue.currentItem" class="queue-current">
      <div class="queue-current__head">
        <span class="status-pill live"><i />正在播放</span>
        <span class="queue-src">{{ sourceLabel(queue.currentItem.source) }}</span>
      </div>
      <div v-if="queue.currentItem.title" class="queue-item__title">
        {{ queue.currentItem.title }}
      </div>
      <div class="queue-content">{{ queue.currentItem.content_preview }}</div>
    </div>

    <!-- 高优先级 -->
    <div v-if="queue.highItems.length > 0" class="queue-group">
      <div class="queue-group__head high">高优排队</div>
      <div v-for="item in queue.highItems" :key="item.id" class="queue-item queue-item--high">
        <span class="queue-src">{{ sourceLabel(item.source) }}</span>
        <div v-if="item.title" class="queue-item__title">{{ item.title }}</div>
        <div class="queue-content">{{ item.content_preview }}</div>
      </div>
    </div>

    <!-- 低优先级 -->
    <div v-if="queue.lowItems.length > 0" class="queue-group">
      <div class="queue-group__head low">话术排队</div>
      <div v-for="item in queue.lowItems" :key="item.id" class="queue-item">
        <span class="queue-src">{{ sourceLabel(item.source) }}</span>
        <div v-if="item.title" class="queue-item__title">{{ item.title }}</div>
        <div class="queue-content">{{ item.content_preview }}</div>
      </div>
    </div>

    <el-empty
      v-if="!queue.currentItem && queue.highItems.length === 0 && queue.lowItems.length === 0"
      description="队列为空，等待话术自动补位…"
      :image-size="60"
    />
  </section>
</template>

<script setup lang="ts">
import { useQueueStore } from '@/stores/queue'

const queue = useQueueStore()

function sourceLabel(source: string): string {
  const map: Record<string, string> = { danmaku: '弹幕', gift: '礼物', follow: '关注', script: '话术' }
  return map[source] || source
}

</script>

<style scoped>
.queue-panel {
  padding: 18px;
}

.queue-current {
  padding: 10px 12px;
  border: 1px solid var(--blue-soft);
  border-radius: var(--radius-md);
  background: #f7f8ff;
  margin-bottom: 14px;
}
.queue-current__head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.queue-current .queue-content {
  color: var(--blue-ink);
  font-weight: 600;
}

.queue-group + .queue-group {
  margin-top: 12px;
}
.queue-group__head {
  font-size: 11px;
  font-weight: 600;
  margin-bottom: 6px;
}
.queue-group__head.high {
  color: var(--amber);
}
.queue-group__head.low {
  color: var(--muted);
}

.queue-item {
  padding: 7px 9px;
  border-radius: var(--radius-sm);
  background: var(--slate-soft);
  font-size: 11px;
  margin-bottom: 5px;
}
.queue-item--high {
  background: var(--amber-soft);
}

.queue-src {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 5px;
  background: rgba(255, 255, 255, 0.75);
  border: 1px solid var(--line);
  font-size: 10px;
  font-weight: 600;
  color: #55617a;
}

/* 标题在标签下方的独立一行，过长时省略而不是撑破卡片 */
.queue-item__title {
  margin: 4px 0 2px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.queue-content {
  color: #3a465e;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>

