<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import InlineError from '@/components/InlineError.vue'
import PathInput from '@/components/PathInput.vue'

const app = useAppStore()
const installed = ref(false)
const running = ref(false)
const url = ref<string | null>(null)
const logDir = ref('logs')
const runs = ref<Array<{ name: string; path: string }>>([])
const busy = ref(false)
const error = ref('')
const pendingRemove = ref<string | null>(null)

async function refresh() {
  error.value = ''
  try {
    const res = await api.get('/api/tensorboard/status')
    installed.value = Boolean(res.installed)
    running.value = Boolean(res.running)
    url.value = res.url || null
    runs.value = res.runs || []
  } catch (err: any) {
    error.value = err.message
  }
}

async function start(targetDir?: string) {
  busy.value = true
  error.value = ''
  try {
    const res = await api.post('/api/tensorboard/start', { log_dir: targetDir || logDir.value })
    running.value = Boolean(res.running)
    url.value = res.url || null
    app.toast(app.t('tb.started', undefined, { url: res.url }), 'sage')
  } catch (err: any) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}

async function stop() {
  busy.value = true
  error.value = ''
  try {
    await api.post('/api/tensorboard/stop')
    await refresh()
    app.toast(app.t('tb.stopped'), 'sage')
  } catch (err: any) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}

async function confirmRemoveRun() {
  const name = pendingRemove.value
  if (!name) return
  busy.value = true
  error.value = ''
  try {
    await api.del(`/api/tensorboard/runs/${encodeURIComponent(name)}`)
    pendingRemove.value = null
    await refresh()
    app.toast(app.t('tb.removed', undefined, { name }), 'sage')
  } catch (err: any) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}

onMounted(refresh)
</script>

<template>
  <div class="kg-page wb-tensorboard" :class="{ narrow: !(running && url) }">
    <InlineError :message="error" dismissible @dismiss="error = ''" />

    <DragonGirlCompanion page-key="tensorboard" :size="88">
      <section class="kg-card kg-stack">
      <header class="kg-row wrap">
        <h2>{{ app.t('tb.runs') }}</h2>
        <span v-if="running" class="kg-badge aquamarine">{{ app.t('state.running') }}</span>
        <button type="button" class="kg-btn quiet small kg-end" :disabled="busy" @click="refresh">
          <i class="kg-i kg-i-renew" />{{ app.t('common.refresh') }}
        </button>
      </header>
      <div v-if="!installed" class="kg-note waits">
        <i class="kg-i kg-i-information" />
        <div class="words">
          <b>{{ app.t('tb.missing') }}</b>
          <p>{{ app.t('tb.hint') }}</p>
        </div>
      </div>
      <div v-if="running" class="kg-bar">
        <a v-if="url" class="kg-btn small" :href="url" target="_blank" rel="noopener">
          <i class="kg-i kg-i-launch" />{{ app.t('common.newTab') }}
        </a>
        <button type="button" class="kg-btn stop small" :disabled="busy" @click="stop">
          <i class="kg-i kg-i-stop-filled-alt" />{{ app.t('common.stop') }}
        </button>
      </div>
      <div v-else class="kg-bar">
        <label for="log-dir" class="kg-muted">{{ app.t('tb.folder') }}</label>
        <div class="kg-grow wb-tb-path">
          <PathInput id="log-dir" v-model="logDir" mode="dir" placeholder="logs" :disabled="busy" />
        </div>
        <button type="button" class="kg-btn main" :disabled="!installed || busy" :aria-busy="busy" @click="start()">
          <i class="kg-i kg-i-play" />{{ app.t('tb.launch') }}
        </button>
      </div>
      </section>
    </DragonGirlCompanion>

    <iframe v-if="running && url" class="wb-iframe" :src="url" title="TensorBoard" />

    <div v-else-if="!runs.length" class="kg-card kg-empty">
      <i class="kg-i kg-i-activity" />
      <b>{{ app.t('tb.empty') }}</b>
      <span class="kg-mono">logs/</span>
    </div>

    <div v-else class="kg-card flush">
      <ul class="kg-list">
        <li v-for="r in runs" :key="r.name" class="kg-item">
          <span class="body">
            <span class="title kg-mono">{{ r.name }}</span>
            <span class="sub kg-mono">{{ r.path }}</span>
          </span>
          <div class="acts">
            <button type="button" class="kg-btn small" :disabled="!installed || busy" @click="start(r.path)">
              {{ app.t('common.view') }}
            </button>
            <button type="button" class="kg-btn stop quiet small" :disabled="busy" @click="pendingRemove = r.name">
              {{ app.t('common.remove') }}
            </button>
          </div>
        </li>
      </ul>
    </div>

    <ConfirmDialog
      :open="!!pendingRemove"
      :title="app.t('tb.confirmRemoveTitle')"
      :confirm-label="app.t('tb.removeAction')"
      :cancel-label="app.t('common.keep')"
      destructive
      :busy="busy"
      @confirm="confirmRemoveRun"
      @cancel="pendingRemove = null"
    >
      <p>{{ app.t('tb.confirmRemoveBody', undefined, { name: pendingRemove || '' }) }}</p>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.wb-tb-path { flex-basis: 14rem; min-width: 0; }
.wb-iframe {
  width: 100%;
  height: max(62dvh, calc(100dvh - 15rem));
  border: 1px solid var(--kg-line);
  border-radius: var(--kg-radius-card);
  background: var(--kg-canvas);
}
</style>
