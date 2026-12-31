<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api/client'
import UnifiedTestPage from '@/components/UnifiedTestPage.vue'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import type { LineField } from '@/utils/lineGroups'
import type { TestRun } from '@/stores/linePipeline'
import { useUnsavedGuard } from '@/utils/useUnsavedGuard'

const app = useAppStore()
const daemon = useDaemonStore()

const schema = ref<LineField[]>([])
const values = ref<Record<string, any>>({})
const savedJson = ref('')
const testRuns = ref<TestRun[]>([])
const draft = ref<{ text: string; baseline: string }>()
const pendingJson = ref(false)
const ready = ref(false)
const loading = ref(true)
const saving = ref(false)
const running = ref(false)
const pageError = ref('')

const busy = computed(() => loading.value || saving.value || running.value)
const locked = computed(() => busy.value || pendingJson.value || !ready.value)
const dirty = computed(
  () => pendingJson.value || (!!savedJson.value && JSON.stringify(values.value) !== savedJson.value),
)

useUnsavedGuard(dirty, {
  onDiscard: () => {
    if (savedJson.value) values.value = JSON.parse(savedJson.value)
    draft.value = undefined
    pendingJson.value = false
  },
})

async function refresh() {
  loading.value = !ready.value
  pageError.value = ''
  try {
    const res = await api.get('/api/anima/test/state')
    if (!ready.value) {
      schema.value = res.schema || []
      values.value = { ...(res.values || {}) }
      savedJson.value = JSON.stringify(values.value)
      ready.value = true
    }
    testRuns.value = res.test_runs || []
  } catch (err: any) {
    pageError.value = err.message || app.t('train.loadError')
  } finally {
    loading.value = false
  }
}

async function save() {
  saving.value = true
  pageError.value = ''
  try {
    const snapshot = JSON.parse(JSON.stringify(values.value))
    await api.post('/api/anima/test/save', { values: snapshot })
    savedJson.value = JSON.stringify(snapshot)
    app.toast(app.t('moss.saved'), 'sage')
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    saving.value = false
  }
}

async function run() {
  running.value = true
  pageError.value = ''
  try {
    const snapshot = JSON.parse(JSON.stringify(values.value))
    await api.post('/api/anima/test/save', { values: snapshot })
    savedJson.value = JSON.stringify(snapshot)
    const res = await api.post('/api/anima/test/run', { values: snapshot })
    const ids = (res.jobs || []).map((j: { job_id: string }) => j.job_id).join(', ')
    app.toast(app.t('queue.queued', undefined, { job: 'Anima', id: ids }), 'sage')
    await daemon.refresh()
    if (res.jobs?.[0]?.job_id) {
      daemon.watchJobLogs(res.jobs[0].job_id)
      app.consoleOpen = true
    }
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    running.value = false
  }
}

function openGuide() {
  app.showExplain(app.t('anima.testTitle'), app.t('anima.testHelp'), 'method')
}

watch(() => daemon.activeJobId, (cur, prev) => {
  if (prev && prev !== cur) void refresh()
})
watch(() => app.lang, () => {
  if (app.explainDrawer.open && app.explainDrawer.source === 'method') openGuide()
})

onMounted(refresh)
</script>

<template>
  <UnifiedTestPage
    v-model="values"
    v-model:pending="pendingJson"
    v-model:source="draft"
    line="anima"
    page-key="test"
    :title="app.t('anima.testTitle')"
    :path="values.out_dir"
    :schema="schema"
    :test-runs="testRuns"
    :ready="ready"
    :loading="loading"
    :saving="saving"
    :running="running"
    :busy="busy"
    :locked="locked"
    :dirty="dirty"
    :error="pageError"
    @explain="openGuide"
    @refresh="refresh"
    @save="save"
    @run="run"
    @dismiss-error="pageError = ''"
  />
</template>
