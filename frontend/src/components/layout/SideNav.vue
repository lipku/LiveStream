<template>
  <nav class="sidebar">
    <!-- 品牌 -->
    <div class="brand-row">
      <div class="brand-mark"><el-icon :size="15"><Monitor /></el-icon></div>
      <div class="brand-name">LiveStream</div>
      <div class="brand-tag">STUDIO</div>
    </div>

    <!-- 工作区（本项目只有一个工作区，这里只做标识，不可切换） -->
    <div class="workspace-switch">
      <div class="workspace-avatar">L</div>
      <div class="workspace-copy">
        <b>本地直播工作区</b>
        <span>数字人直播控制端</span>
      </div>
    </div>

    <!-- 分组导航 -->
    <div class="main-nav">
      <div v-for="group in NAV_GROUPS" :key="group.heading" class="nav-group">
        <div class="nav-heading">{{ group.heading }}</div>
        <router-link
          v-for="item in group.items"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ selected: isActive(item.path) }"
        >
          <el-icon :size="15"><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
          <span v-if="item.badge" class="nav-badge">{{ item.badge }}</span>
          <i class="nav-status-dot" />
        </router-link>
      </div>
    </div>

    <!-- 底部：后端连接状态 -->
    <div class="sidebar-bottom">
      <div class="conn-row">
        <i class="conn-dot" :class="{ on: wsConnected }" />
        <span>{{ wsConnected ? '已连接后端服务' : '后端服务未连接' }}</span>
      </div>
      <div class="conn-hint">LiveTalking · {{ livestream.ltBaseUrl }}</div>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Monitor } from '@element-plus/icons-vue'
import { NAV_GROUPS } from './nav'
import { wsClient } from '@/api/ws'
import { useLivestreamStore } from '@/stores/livestream'

const route = useRoute()
const livestream = useLivestreamStore()

/** 只有根路径精确匹配，其余按前缀匹配（子路由也能让父项高亮） */
function isActive(path: string): boolean {
  return path === '/' ? route.path === '/' : route.path.startsWith(path)
}

const wsConnected = computed(() => wsClient.connected.value)
</script>

<style scoped>
.sidebar {
  width: 100%;
  height: 100%;
  padding: 14px 12px 12px;
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border-right: 1px solid var(--line);
}

/* ── 品牌 ── */
.brand-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 2px 6px 12px;
}
.brand-mark {
  width: 27px;
  height: 27px;
  flex: none;
  border-radius: 9px;
  background: var(--blue);
  color: #fff;
  display: grid;
  place-items: center;
}
.brand-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  letter-spacing: -0.2px;
}
.brand-tag {
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.8px;
  color: var(--blue-ink);
  background: var(--blue-soft);
  padding: 2px 5px;
  border-radius: 5px;
}

/* ── 工作区 ── */
.workspace-switch {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 9px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  margin-bottom: 14px;
}
.workspace-avatar {
  width: 26px;
  height: 26px;
  flex: none;
  border-radius: 8px;
  background: var(--blue-soft);
  color: var(--blue-ink);
  font-size: 11px;
  font-weight: 700;
  display: grid;
  place-items: center;
}
.workspace-copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.workspace-copy b {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.workspace-copy span {
  font-size: 9px;
  color: var(--muted);
}

/* ── 导航 ── */
.main-nav {
  flex: 1;
  overflow-y: auto;
  margin: 0 -4px;
  padding: 0 4px;
}
.nav-group + .nav-group {
  margin-top: 12px;
}
.nav-heading {
  font-size: 10px;
  font-weight: 600;
  color: #99a4b4;
  padding: 0 9px 5px;
  letter-spacing: 0.2px;
}
.nav-item {
  display: flex;
  align-items: center;
  gap: 9px;
  height: 34px;
  padding: 0 9px;
  margin-bottom: 1px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  color: #55617a;
  text-decoration: none;
  transition: background 0.12s, color 0.12s;
}
.nav-item:hover {
  background: #f4f6fb;
  color: var(--ink);
}
.nav-item.selected {
  background: var(--blue-soft);
  color: var(--blue-ink);
  font-weight: 600;
}
.nav-item .el-icon {
  flex: none;
}
.nav-badge {
  flex: none;
  padding: 1px 5px;
  border-radius: 5px;
  background: var(--amber-soft);
  color: var(--amber);
  font-size: 9px;
  font-weight: 600;
  line-height: 1.5;
  white-space: nowrap;
}
.nav-status-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  margin-left: auto;
  flex: none;
  background: #2fb58a;
}

/* ── 底部连接状态 ── */
.sidebar-bottom {
  border-top: 1px solid var(--line);
  padding: 10px 9px 2px;
  margin-top: 10px;
}
.conn-row {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: #55617a;
}
.conn-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  background: #c2cad9;
  flex: none;
}
.conn-dot.on {
  background: #2fb58a;
}
.conn-hint {
  margin-top: 3px;
  font-size: 9px;
  color: #99a4b4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
