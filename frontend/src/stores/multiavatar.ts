import { defineStore } from 'pinia'
import { ref } from 'vue'
import { listMultiavatar } from '@/api/admin'
import { useLivestreamStore } from '@/stores/livestream'
import type { MultiavatarAction } from '@/types'

export const useMultiavatarStore = defineStore('multiavatar', () => {
  const livestream = useLivestreamStore()
  const actions = ref<MultiavatarAction[]>([])
  const loading = ref(false)

  async function fetchAll() {
    loading.value = true
    try {
      actions.value = await listMultiavatar(livestream.ltBaseUrl)
    } finally {
      loading.value = false
    }
  }

  return { actions, loading, fetchAll }
})
