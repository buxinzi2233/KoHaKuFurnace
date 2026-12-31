<script setup lang="ts">
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import FormActions from '@/components/FormActions.vue'
import InlineError from '@/components/InlineError.vue'
import LineStageEditor from '@/components/LineStageEditor.vue'
import MethodCard from '@/components/MethodCard.vue'
import MethodPicker from '@/components/MethodPicker.vue'
import MossOutputs from '@/components/MossOutputs.vue'
import type { TestRun } from '@/stores/linePipeline'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import { adapterOptions, stages } from '@/utils/lineGroups'
import { useMossForm } from '@/utils/useMossForm'
import { useUnsavedGuard } from '@/utils/useUnsavedGuard'
import { computed, onMounted, ref, watch } from 'vue'

const app = useAppStore()
const daemon = useDaemonStore()

const loading = ref(true)
const saving = ref(false)
const running = ref(false)
const pageError = ref('')
const tasks = ref<string[]>([])
const taskOptions = computed(() =>
  tasks.value.map(key => ({
    key,
    label: app.t('task.' + key, key),
    description: app.t('taskDesc.' + key, ''),
  })),
)
const activeTask = ref('')
const activeTaskLabel = computed(() => app.t('task.' + activeTask.value, activeTask.value))
const activeTaskDesc = computed(() => app.t('taskDesc.' + activeTask.value, ''))
const {
  activeTab, schemas, values, presetLabel, initialize, pendingJson, presetValues, dirty, markSaved,
} = useMossForm('cache')
const ready = ref(false)
const busy = computed(() => saving.value || running.value || loading.value)
const locked = computed(() => busy.value || pendingJson.value)
const staged = ref<{ count: number | null; path: string }>({ count: null, path: '' })
const cacheCounts = ref<Record<string, any>>({})
const testRuns = ref<TestRun[]>([])

useUnsavedGuard(dirty)

function updateSummary(res: Record<string, any>) {
  staged.value = res.staged || { count: null, path: '' }
  cacheCounts.value = res.cache_counts || {}
  testRuns.value = res.test_runs || []
}

let summaryRequest = 0
async function refreshSummary() {
  if (!ready.value || loading.value) return
  const id = ++summaryRequest
  pageError.value = ''
  try {
    const res = await api.get('/api/moss/i2i/state?task=' + encodeURIComponent(activeTask.value))
    if (id === summaryRequest && res.task === activeTask.value) updateSummary(res)
  } catch (err: any) {
    if (id === summaryRequest) pageError.value = err.message
  }
}

watch(() => daemon.activeJobId, (current, previous) => {
  if (previous && previous !== current) void refreshSummary()
})

async function loadState(task?: string) {
  summaryRequest++
  loading.value = true
  pageError.value = ''
  try {
    const q = task ? `?task=${encodeURIComponent(task)}` : ''
    const res = await api.get(`/api/moss/i2i/state${q}`)
    tasks.value = res.tasks || []
    activeTask.value = res.task || ''
    if (res.schemas && res.values) initialize(res.schemas, res.values)
    ready.value = Boolean(res.schemas && res.values && activeTask.value)
    updateSummary(res)
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    loading.value = false
  }
}

const configPath = computed(() => activeTask.value
  ? 'configs/moss/i2i/' + activeTask.value + '/' + (activeTab.value === 'test' ? 'generate' : activeTab.value) + '.toml'
  : '')

async function persist() {
  const snapshot = JSON.parse(JSON.stringify(values.value))
  await api.post('/api/moss/i2i/save', { task: activeTask.value, ...snapshot })
  markSaved(snapshot)
  return snapshot
}

async function save() {
  if (!activeTask.value) return
  saving.value = true
  pageError.value = ''
  try {
    await persist()
    app.toast(app.t('i2i.saved'), 'sage')
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    saving.value = false
  }
}

async function run(action: 'stage' | 'cache' | 'prep_chain' | 'train' | 'test' | 'train_chain') {
  if (!activeTask.value) return
  running.value = true
  pageError.value = ''
  try {
    const snapshot = await persist()
    const res = await api.post('/api/moss/i2i/run', {
      task: activeTask.value,
      action,
      ...snapshot,
    })
    const ids = (res.jobs || []).map((j: any) => j.job_id).join(', ')
    app.toast(app.t('queue.queued', undefined, { job: `MOSS i2i (${activeTask.value})`, id: ids }), 'sage')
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

const activeAlgo = computed(() => String(values.value.train.algo || 'lora'))
const adapterHint = computed(() => app.t('moss.adapterDesc.' + activeAlgo.value, ''))
const adapters = computed(() =>
  adapterOptions(schemas.value.train, key => app.t('moss.adapterDesc.' + key, '')),
)

function stageDone(stage: typeof stages[number]) {
  if (stage === 'cache') return Boolean(staged.value.count && Number(cacheCounts.value.pairs || 0) > 0)
  return false
}

function openGuide() {
  const stageLabel = app.t('moss.stage.' + activeTab.value, activeTab.value)
  const parts = [
    `<h4>${activeTaskLabel.value}</h4><p>${activeTaskDesc.value || app.t('moss.i2iHelp')}</p>`,
    `<p>${app.t('moss.i2iHelp')}</p>`,
  ]
  if (activeTab.value === 'train') {
    parts.push(`<h4>${app.t('editor.adapter')} — ${activeAlgo.value}</h4><p>${adapterHint.value}</p>`)
  }
  app.showExplain(`${activeTaskLabel.value} — ${stageLabel}`, parts.join(''), 'method')
}

watch([activeTask, activeTab, activeAlgo, () => app.lang], () => {
  if (!app.explainDrawer.open) return
  if (app.explainDrawer.source === 'method' && activeTask.value) openGuide()
  else app.closeExplain()
})

onMounted(() => loadState())
</script>

<template>
  <div class="kg-page">
    <DragonGirlCompanion page-key="moss_i2i" :size="88">
      <MethodCard :title="app.t('editor.pairTask')" :path="configPath" :guide="!!activeTask" @explain="openGuide">
      <template #actions>
        <button type="button" class="kg-btn quiet small flush-end" :disabled="busy" @click="refreshSummary">
          <i class="kg-i kg-i-renew" />{{ app.t('common.refresh') }}
        </button>
      </template>

      <MethodPicker
        menu
        :options="taskOptions"
        :selected="activeTask"
        :disabled="locked"
        :hint="activeTaskDesc"
        :label="app.t('i2i.task')"
        @choose="loadState"
      />

      <!-- Official .kg-steps eliminates double-layer kg-seg + kg-tabs visual collision -->
      <div class="kg-field all">
        <span class="name">{{ app.t('editor.stage') }}</span>
        <ol class="kg-steps wb-i2i-steps" :aria-label="app.t('nav.mossI2i')">
          <li
            v-for="stage in stages"
            :key="stage"
            :class="{ done: stageDone(stage) }"
            :aria-current="activeTab === stage ? 'step' : undefined"
          >
            <button
              type="button"
              class="wb-step-btn"
              :disabled="locked"
              @click="activeTab = stage"
            >
              {{ app.t(stage === 'cache' ? 'i2i.stageCache' : stage === 'train' ? 'nav.config' : 'nav.mossTest') }}
            </button>
          </li>
        </ol>
        <div class="kg-parts wb-i2i-summary">
          <span class="kg-badge" :title="staged.path" :class="{ sage: staged.count != null }">
            {{ staged.count != null ? app.t('i2i.staged', undefined, { count: staged.count }) : app.t('i2i.pending') }}
          </span>
          <span v-for="(count, key) in cacheCounts" :key="key">
            {{ app.t('moss.scan.' + key, key) }} <b class="kg-mono">{{ count }}</b>
          </span>
        </div>
      </div>

      <template #detail>
        <MethodPicker
          v-if="activeTab === 'train'"
          :options="adapters"
          :selected="activeAlgo"
          :disabled="locked"
          :label="app.t('editor.adapter')"
          :hint="adapterHint"
          @choose="values.train.algo = $event"
        />
      </template>
      </MethodCard>
    </DragonGirlCompanion>

    <InlineError
      :message="pageError"
      :retry-label="!ready ? app.t('common.refresh') : undefined"
      :dismissible="ready"
      @retry="loadState(activeTask)"
      @dismiss="pageError = ''"
    />

    <div v-if="loading" class="kg-card kg-bones wb-editor-skeleton">
      <span class="kg-bone" style="--w: 38%; --h: 1.1rem" />
      <span class="kg-bone" style="--w: 92%; --h: 0.85rem" />
      <span class="kg-bone" style="--w: 75%; --h: 0.85rem" />
    </div>
    <template v-else-if="ready">
      <LineStageEditor
        :key="activeTask + '-' + activeTab"
        v-model="values[activeTab]"
        v-model:pending="pendingJson"
        line="moss"
        :stage="activeTab"
        :schema="schemas[activeTab]"
        :preset="presetValues"
        :busy="busy"
      />
      <MossOutputs
        v-if="activeTab === 'test'"
        :title="app.t('moss.recent')"
        :runs="testRuns"
        :busy="busy"
        page-key="moss_i2i"
        @refresh="refreshSummary"
      />
    </template>

    <FormActions
      v-if="ready"
      :dirty="dirty"
      :saving="saving"
      :disabled="locked"
      :context="[activeTaskLabel, presetLabel].filter(Boolean).join(' / ')"
      @save="save"
    >
      <template v-if="activeTab === 'cache'" #secondary>
        <button type="button" class="kg-btn" :disabled="locked" @click="run('stage')">
          {{ app.t('i2i.stageOnly') }}
        </button>
        <button type="button" class="kg-btn" :disabled="locked" @click="run('cache')">
          {{ app.t('i2i.cacheOnly') }}
        </button>
      </template>
      <template v-else-if="activeTab === 'train'" #secondary>
        <button type="button" class="kg-btn" :disabled="locked" @click="run('train_chain')">
          <i class="kg-i kg-i-flow-stream" />{{ app.t('i2i.trainAndTest') }}
        </button>
      </template>
      <button
        type="button"
        class="kg-btn main"
        :disabled="locked"
        :aria-busy="running"
        @click="run(activeTab === 'cache' ? 'prep_chain' : activeTab)"
      >
        <i class="kg-i kg-i-play" />
        {{ app.t(activeTab === 'cache' ? 'i2i.stageAndCache' : activeTab === 'train' ? 'train.start' : 'moss.runTest') }}
      </button>
    </FormActions>
  </div>
</template>

<style scoped>
.wb-i2i-steps {
  margin-block: var(--kg-space-1) var(--kg-space-2);
}
.wb-step-btn {
  text-align: start;
  color: inherit;
  font: inherit;
  white-space: nowrap;
}
.wb-step-btn:hover:not(:disabled) {
  color: var(--kg-ink-iolite);
}
.wb-i2i-summary {
  align-items: center;
}
</style>
