import { defineStore } from 'pinia'
import { ref } from 'vue'
import { listAvatars } from '@/api/admin'
import { useLivestreamStore } from '@/stores/livestream'
import type { AdminAvatar } from '@/types'

export const useAvatarsStore = defineStore('avatars', () => {
  const livestream = useLivestreamStore()
  const avatars = ref<AdminAvatar[]>([])
  const loading = ref(false)

  async function fetchAll() {
    loading.value = true
    try {
      avatars.value = await listAvatars(livestream.ltBaseUrl)
    } finally {
      loading.value = false
    }
  }

  /** 按 avatar_id 查 model_type（动作编排需要用它拼 offer 参数） */
  function modelTypeOf(avatarId: string): string {
    return avatars.value.find((a) => a.avatar_id === avatarId)?.model_type || ''
  }

  function nameOf(avatarId: string): string {
    return avatars.value.find((a) => a.avatar_id === avatarId)?.name || ''
  }

  return { avatars, loading, fetchAll, modelTypeOf, nameOf }
})
