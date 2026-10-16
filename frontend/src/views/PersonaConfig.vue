<template>
  <div>
    <PageTitle
      eyebrow="PERSONA"
      title="人设配置"
      description="数字人的人设提示词决定它如何理解弹幕、以什么语气回复。"
    />
    <section class="panel persona-panel">
      <PersonaForm />
    </section>
  </div>
</template>

<script setup lang="ts">
import PageTitle from '@/components/layout/PageTitle.vue'
import PersonaForm from '@/components/persona/PersonaForm.vue'
</script>

<style scoped>
.persona-panel {
  padding: 18px;
}
</style>
