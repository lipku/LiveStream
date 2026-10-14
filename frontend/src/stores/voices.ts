import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getVoices } from '@/api/voices'
import type { Voice } from '@/types'

export const useVoicesStore = defineStore('voices', () => {
  const voices = ref<Voice[]>([])
  const loading = ref(false)

  async function fetchAll() {
    loading.value = true
    try {
      voices.value = await getVoices()
    } finally {
      loading.value = false
    }
  }

  return { voices, loading, fetchAll }
})
