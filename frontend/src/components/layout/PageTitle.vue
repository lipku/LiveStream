<template>
  <div class="page-title">
    <div class="page-title__copy">
      <div v-if="eyebrow" class="eyebrow">{{ eyebrow }}</div>
      <h1>{{ title }}</h1>
      <p v-if="description">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="page-title__actions">
      <slot name="actions" />
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  /** 标题上方的大写小字，如 LIVE CONTROL ROOM */
  eyebrow?: string
  title: string
  description?: string
}>()
</script>

<style scoped>
.page-title {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 20px;
}
.page-title__copy h1 {
  margin: 4px 0 0;
  font-size: 24px;
  font-weight: 650;
  letter-spacing: -0.7px;
  color: #202c40;
  line-height: 1.25;
}
.page-title__copy p {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--muted);
  max-width: 720px;
}
.page-title__actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
  padding-top: 14px;
}
</style>
