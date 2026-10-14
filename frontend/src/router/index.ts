import { createRouter, createWebHashHistory } from 'vue-router'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: '/',
      name: 'Dashboard',
      component: () => import('@/views/Dashboard.vue'),
    },
    {
      path: '/avatars',
      name: 'Avatars',
      component: () => import('@/views/AvatarManager.vue'),
    },
    {
      path: '/multiavatar',
      name: 'Multiavatar',
      component: () => import('@/views/MultiavatarManager.vue'),
    },
    {
      path: '/persona',
      name: 'Persona',
      component: () => import('@/views/PersonaConfig.vue'),
    },
    {
      path: '/scripts',
      name: 'Scripts',
      component: () => import('@/views/ScriptManager.vue'),
    },
    {
      path: '/voices',
      name: 'Voices',
      component: () => import('@/views/VoiceManager.vue'),
    },
    {
      path: '/knowledge',
      name: 'Knowledge',
      component: () => import('@/views/KnowledgeBase.vue'),
    },
    {
      path: '/settings',
      name: 'Settings',
      component: () => import('@/views/SettingsView.vue'),
    },
  ],
})

export default router
