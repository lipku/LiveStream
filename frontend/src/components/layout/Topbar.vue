<template>
  <header class="topbar">
    <div class="breadcrumb">
      <span>工作台</span>
      <el-icon :size="11"><ArrowRight /></el-icon>
      <b>{{ pageLabel }}</b>
    </div>

    <div class="topbar-right">
      <!-- 全局搜索：本项目页面不多，这里只做占位，不接检索逻辑 -->
      <div class="global-search">
        <el-icon :size="13"><Search /></el-icon>
        <input placeholder="搜索形象、音色、话术、知识库" readonly />
      </div>
      <button class="top-icon" title="通知" @click="notify('当前没有新的系统通知')">
        <el-icon :size="15"><Bell /></el-icon>
      </button>
      <button class="top-icon" title="帮助" @click="notify('帮助中心为占位入口')">
        <el-icon :size="15"><QuestionFilled /></el-icon>
      </button>
      <span class="top-text">帮助</span>
    </div>
  </header>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowRight, Bell, QuestionFilled, Search } from '@element-plus/icons-vue'
import { PAGE_LABELS } from './nav'

const route = useRoute()

const pageLabel = computed(() => PAGE_LABELS[route.path] ?? '直播控制')

function notify(msg: string) {
  ElMessage.info(msg)
}
</script>

<style scoped>
.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  height: var(--topbar-h);
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 0 26px;
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--line);
}

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  color: var(--muted);
}
.breadcrumb b {
  color: var(--ink);
  font-weight: 600;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 6px;
}

.global-search {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 235px;
  height: 34px;
  padding: 0 11px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: #f8fafd;
  color: #99a4b4;
}
.global-search input {
  flex: 1;
  min-width: 0;
  border: 0;
  background: transparent;
  outline: none;
  font: inherit;
  font-size: 11px;
  color: var(--ink);
  cursor: default;
}
.global-search input::placeholder {
  color: #99a4b4;
}

.top-icon {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: #55617a;
  cursor: pointer;
  transition: background 0.12s, color 0.12s;
}
.top-icon:hover {
  background: var(--blue-soft);
  color: var(--blue-ink);
}

.top-text {
  font-size: 12px;
  color: #55617a;
}
</style>
