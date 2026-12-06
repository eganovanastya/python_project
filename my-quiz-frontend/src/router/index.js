import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../HomeView.vue'
import PlayerView from '../PlayerView.vue'
import HostView from '../HostView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView
    },
    {
      path: '/player/:code/:username',
      name: 'player',
      component: PlayerView,
      props: true
    },
    {
      path: '/host/:code',
      name: 'host',
      component: HostView,
      props: true
    }
  ],
})

export default router
