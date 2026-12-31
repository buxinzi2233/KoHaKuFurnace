<script setup lang="ts">
import { computed } from 'vue'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import LineSwitch from './LineSwitch.vue'

defineProps<{ collapsed?: boolean; drawer?: boolean }>()
const emit = defineEmits<{ expand: []; navigate: [] }>()
const app = useAppStore()
const daemon = useDaemonStore()

const lineTitle = computed(() =>
  app.modelMode === 'moss'
    ? 'MOSS-Image'
    : app.modelMode === 'qwen'
      ? 'Qwen-Image-2.1'
      : 'Anima LoRA',
)

// Natural human workflow order: Overview & Curation -> Preprocess -> Train -> Test -> Extensions.
const startItems = [
  ['/', 'home', 'workbench'],
  ['/curation', 'paint-brush', 'curation'],
]

const lineWorkflows = computed(() => {
  const mode = app.modelMode
  const prep = mode === 'moss' ? '/moss/preprocess' : mode === 'qwen' ? '/qwen/preprocess' : '/preprocess'
  const train = mode === 'moss' ? '/moss/train' : mode === 'qwen' ? '/qwen/train' : '/train'
  const test = mode === 'moss' ? '/moss/test' : mode === 'qwen' ? '/qwen/test' : '/test'
  return [
    [prep, 'flow-stream', 'preprocess'],
    [train, 'settings-adjust', 'config'],
    [test, 'image', 'mossTest'],
    ...(mode === 'moss'
      ? [['/moss/i2i', 'compare', 'mossI2i']]
      : mode === 'anima'
        ? [
            ['/easycontrol', 'compare', 'easycontrol'],
            ['/merge', 'connect', 'merge'],
            ['/experimental', 'gem', 'experimental'],
          ]
        : []),
  ]
})

const tools = [
  ['/queue', 'list', 'queue'],
  ['/tensorboard', 'activity', 'tensorboard'],
  ['/models', 'catalog', 'models'],
  ['/kernels', 'chip', 'kernels'],
  ['/guidebook', 'document', 'guide'],
]

const groups = computed(() => [
  { title: app.t('nav.startGroup'), items: startItems },
  { title: lineTitle.value, items: lineWorkflows.value },
  { title: app.t('nav.tools'), items: tools },
])

// Kohaku Gems seven-gem contract: active working = aquamarine (busy); ready/idle daemon = sage (done).
const status = computed(() => {
  if (!daemon.running) return { dot: 'away', label: 'home.idle' }
  if (daemon.paused) return { dot: 'waiting', label: 'state.paused' }
  if (daemon.activeJob) return { dot: 'busy', label: 'state.running' }
  return { dot: 'done', label: 'home.ready' }
})
</script>

<template>
  <nav class="kg-rail wb-rail" :aria-label="app.t('nav.primary')">
    <div v-if="!drawer" class="head">
      <button
        v-if="collapsed"
        class="kg-btn icon quiet"
        type="button"
        :title="app.t('nav.primary')"
        :aria-label="app.t('nav.primary')"
        @click="emit('expand')"
      >
        <i class="kg-i kg-i-menu" />
      </button>
      <template v-else>
        <i class="kg-i kg-i-gem kg-amber" />
        <strong class="kg-brand">KoHaKu<span>Furnace</span></strong>
      </template>
    </div>
    <LineSwitch v-if="!collapsed" class="wide" />

    <section v-for="group in groups" :key="group.title" class="wb-nav-group">
      <h2 v-if="!collapsed" class="kg-label">{{ group.title }}</h2>
      <RouterLink
        v-for="[to, icon, key] in group.items"
        :key="to"
        :to="to"
        class="kg-nav"
        :aria-label="app.t('nav.' + key)"
        :title="collapsed ? app.t('nav.' + key) : undefined"
        @click="emit('navigate')"
      >
        <i class="kg-i" :class="'kg-i-' + icon" aria-hidden="true" />
        <span v-if="!collapsed" class="word kg-clip">{{ app.t('nav.' + key) }}</span>
        <span v-if="!collapsed && key === 'queue' && daemon.jobs.length" class="fact">
          <span v-if="daemon.activeJob || daemon.queuedCount" class="kg-dot" :class="daemon.activeJob ? 'busy' : 'waiting'" />
          <span class="kg-count still">{{ daemon.jobs.length }}</span>
        </span>
      </RouterLink>
    </section>

    <div class="foot">
      <RouterLink
        v-if="!collapsed"
        class="kg-card wb-status"
        to="/queue"
        @click="emit('navigate')"
      >
        <span class="kg-dot" :class="status.dot" />
        <span class="kg-clip">{{ app.t(status.label) }}</span>
        <i class="kg-i kg-i-chevron-right kg-end" />
      </RouterLink>
      <RouterLink
        v-else
        class="kg-nav"
        to="/queue"
        :aria-label="app.t(status.label)"
        :title="app.t(status.label)"
        @click="emit('navigate')"
      >
        <span class="kg-dot" :class="status.dot" />
      </RouterLink>
      <RouterLink
        class="kg-nav"
        to="/settings"
        :aria-label="app.t('nav.settings')"
        :title="collapsed ? app.t('nav.settings') : undefined"
        @click="emit('navigate')"
      >
        <i class="kg-i kg-i-settings" />
        <span v-if="!collapsed" class="word">{{ app.t('nav.settings') }}</span>
      </RouterLink>
    </div>
  </nav>
</template>
