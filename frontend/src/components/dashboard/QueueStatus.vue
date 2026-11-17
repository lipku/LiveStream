<template>
  <section class="panel queue-panel">
    <div class="panel-heading">
      <div>
        <h2>播放队列</h2>
        <p>高优 {{ queue.highItems.length }} · 低优 {{ queue.lowItems.length }}</p>
      </div>
      <div class="queue-actions">
        <!-- 开播后默认暂停；还没播过任何内容时按钮显示为「开始播放」 -->
        <el-button
          v-if="live.queuePaused"
          size="small"
          type="primary"
          :disabled="!live.running"
          @click="handleResume"
        >
          <el-icon><VideoPlay /></el-icon> {{ queue.currentItem ? '继续' : '开始播放' }}
        </el-button>
        <el-button v-else size="small" :disabled="!live.running" @click="handlePause">
          <el-icon><VideoPause /></el-icon> 暂停
        </el-button>
      </div>
    </div>

    <!-- 等待开始：开播后不会自动说第一条话术 -->
    <div
      v-if="live.running && live.queuePaused && !queue.currentItem"
      class="queue-paused"
    >
      <span class="status-pill scheduled"><i />等待开始</span>
      <span>话术已就绪，点「开始播放」后数字人才开始说第一条</span>
    </div>

    <!-- 暂停提示：当前这条播完就停下 -->
    <div v-else-if="live.running && live.queuePaused" class="queue-paused">
      <span class="status-pill scheduled"><i />已暂停</span>
      <span>播完当前内容后暂停，点「继续」恢复</span>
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
      :description="live.running && live.queuePaused && !queue.currentItem ? '等待开始播放…' : '队列为空，等待话术自动补位…'"
      :image-size="60"
    />
  </section>
</template>

<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { useQueueStore } from '@/stores/queue'
import { useLivestreamStore } from '@/stores/livestream'

const queue = useQueueStore()
const live = useLivestreamStore()

function sourceLabel(source: string): string {
  const map: Record<string, string> = { danmaku: '弹幕', gift: '礼物', follow: '关注', script: '话术' }
  return map[source] || source
}

/** 暂停：当前这条播完后不再出队 */
async function handlePause() {
  try {
    await live.pauseQueue()
    ElMessage.success('已暂停：当前内容播完后不再播放下一话术')
  } catch {
    // error handled by interceptor
  }
}

/** 继续：立即接着播下一条（开播后的首次点击即开始播放） */
async function handleResume() {
  try {
    await live.resumeQueue()
    ElMessage.success(queue.currentItem ? '已继续自动播放' : '已开始播放话术')
  } catch {
    // error handled by interceptor
  }
}

</script>

<style scoped>
.queue-panel {
  padding: 18px;
}

/* 暂停 / 继续 */
.queue-actions {
  flex: none;
  display: flex;
  align-items: center;
}

.queue-paused {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  background: var(--amber-soft);
  font-size: 11px;
  line-height: 1.5;
  color: var(--amber);
}
.queue-paused .status-pill {
  flex: none;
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

