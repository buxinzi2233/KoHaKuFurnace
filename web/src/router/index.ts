import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '@/views/HomeView.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
      meta: { titleKey: 'nav.workbench' },
    },
    {
      path: '/curation',
      name: 'curation',
      component: () => import('@/views/CurationView.vue'),
      meta: { titleKey: 'title.curation' },
    },
    // Anima line
    {
      path: '/preprocess',
      name: 'preprocess',
      component: () => import('@/views/PreprocessView.vue'),
      meta: { titleKey: 'nav.preprocess' },
    },
    {
      path: '/train',
      name: 'train',
      component: () => import('@/views/TrainConfigView.vue'),
      meta: { titleKey: 'nav.config' },
    },
    {
      path: '/test',
      name: 'test',
      component: () => import('@/views/AnimaTestView.vue'),
      meta: { titleKey: 'nav.mossTest' },
    },
    {
      path: '/easycontrol',
      name: 'easycontrol',
      component: () => import('@/views/EasyControlView.vue'),
      meta: { titleKey: 'nav.easycontrol' },
    },
    {
      path: '/merge',
      name: 'merge',
      component: () => import('@/views/MergeView.vue'),
      meta: { titleKey: 'title.merge' },
    },
    {
      path: '/experimental',
      name: 'experimental',
      component: () => import('@/views/ExperimentalView.vue'),
      meta: { titleKey: 'nav.experimental' },
    },
    // MOSS-Image line
    {
      path: '/moss/t2i',
      name: 'moss-t2i',
      redirect: to => {
        const { tab, ...query } = to.query
        const path = tab === 'cache' ? '/moss/preprocess' : tab === 'test' ? '/moss/test' : '/moss/train'
        return { path, query, hash: to.hash }
      },
    },
    {
      path: '/moss/preprocess',
      name: 'moss-preprocess',
      component: () => import('@/views/MossPreprocessView.vue'),
      meta: { titleKey: 'nav.preprocess' },
    },
    {
      path: '/moss/train',
      name: 'moss-train',
      component: () => import('@/views/MossTrainView.vue'),
      meta: { titleKey: 'nav.config' },
    },
    {
      path: '/moss/test',
      name: 'moss-test',
      component: () => import('@/views/MossTestView.vue'),
      meta: { titleKey: 'nav.mossTest' },
    },
    {
      path: '/moss/i2i',
      name: 'moss-i2i',
      component: () => import('@/views/MossI2IView.vue'),
      meta: { titleKey: 'nav.mossI2i' },
    },
    // Qwen-Image-2.1 line
    {
      path: '/qwen/preprocess',
      name: 'qwen-preprocess',
      component: () => import('@/views/QwenPreprocessView.vue'),
      meta: { titleKey: 'nav.preprocess' },
    },
    {
      path: '/qwen/train',
      name: 'qwen-train',
      component: () => import('@/views/QwenTrainView.vue'),
      meta: { titleKey: 'nav.config' },
    },
    {
      path: '/qwen/test',
      name: 'qwen-test',
      component: () => import('@/views/QwenTestView.vue'),
      meta: { titleKey: 'nav.mossTest' },
    },
    // Shared tools & settings
    {
      path: '/queue',
      name: 'queue',
      component: () => import('@/views/QueueView.vue'),
      meta: { titleKey: 'title.queue' },
    },
    {
      path: '/tensorboard',
      name: 'tensorboard',
      component: () => import('@/views/TensorBoardView.vue'),
      meta: { titleKey: 'nav.tensorboard' },
    },
    {
      path: '/models',
      name: 'models',
      component: () => import('@/views/ModelsView.vue'),
      meta: { titleKey: 'title.models' },
    },
    {
      path: '/kernels',
      name: 'kernels',
      component: () => import('@/views/KernelsView.vue'),
      meta: { titleKey: 'title.kernels' },
    },
    {
      path: '/guidebook',
      name: 'guidebook',
      component: () => import('@/views/GuidebookView.vue'),
      meta: { titleKey: 'title.guide' },
    },
    {
      path: '/settings',
      name: 'settings',
      component: () => import('@/views/SettingsView.vue'),
      meta: { titleKey: 'nav.settings' },
    },
  ],
})
