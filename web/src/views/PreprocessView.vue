<script setup lang="ts">
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import JsonSource from '@/components/JsonSource.vue'
import ParameterEditor from '@/components/ParameterEditor.vue'
import PreprocessPage from '@/components/PreprocessPage.vue'
import PreprocessPreview from '@/components/PreprocessPreview.vue'
import { resolutionLevels, type Parameter, type ParameterGroup } from '@/utils/parameters'
import { useSizePreview } from '@/utils/useSizePreview'
import { useUnsavedGuard } from '@/utils/useUnsavedGuard'
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'

const app = useAppStore()
const daemon = useDaemonStore()

const loading = ref(true)
const saving = ref(false)
const running = ref(false)
const pageError = ref('')
const confirmDeleteStale = ref(false)

const knobs = ref<Array<{ key: string; section: string; kind: string; default: any; is_caption_step: boolean }>>([])
const values = ref<Record<string, any>>({})
const sourceImageCount = ref(0)
const cacheDir = ref('')
const cacheCounts = ref<{ latents: number; te: number; pe: number }>({ latents: 0, te: 0, pe: 0 })
const cacheStats = computed(() => [
  { label: app.t('moss.scan.images'), value: sourceImageCount.value },
  { label: app.t('moss.scan.latents_cached'), value: cacheCounts.value.latents },
  { label: app.t('prep.textCache'), value: cacheCounts.value.te },
  { label: app.t('prep.featureCache'), value: cacheCounts.value.pe },
])
const exportStale = ref(false)
const cropAnchors = ref<string[]>(['center'])

interface Stage {
  id: 'resize' | 'correct'
  fields: Array<{
    dest: string
    kind?: string
    type?: string
    label?: string
    help?: string
    choices?: string[]
    default?: unknown
  }>
  defaults: Record<string, any>
  values: Record<string, any>
}

const stages = ref<Stage[]>([])
const stageValues = ref<Record<string, Record<string, any>>>({ resize: { target_res: [1024] } })
const source = computed(() => values.value.source_image_dir || 'image_dataset')
const scannedSource = ref('')
const scanCurrent = computed(() => scannedSource.value === source.value)
const settings = computed(() => ({ values: values.value, stages: stageValues.value }))
const settingsJson = computed(() => JSON.stringify(settings.value))
const pendingJson = ref(false)
const savedJson = ref('')
const dirty = computed(() => pendingJson.value || (!!savedJson.value && settingsJson.value !== savedJson.value))
const busy = computed(() => loading.value || saving.value || running.value)
const locked = computed(() => busy.value || pendingJson.value || !savedJson.value)
const resize = computed(() => stageValues.value.resize)
const selectedTiers = computed<number[]>(() => resize.value.target_res)
const tiers = computed(() => resolutionLevels(selectedTiers.value))
const skipped = ref<string[]>([])
const reconcile = ref(false)
const deleteStale = ref(false)
watch(reconcile, enabled => { if (!enabled) deleteStale.value = false })

useUnsavedGuard(dirty, {
  onDiscard: () => {
    if (savedJson.value) {
      const snap = JSON.parse(savedJson.value)
      values.value = snap.values
      stageValues.value = snap.stages
    }
    pendingJson.value = false
  },
})

const previewParams = computed(() => ({
  source_dir: source.value,
  target_res: selectedTiers.value,
  crop_anchor: resize.value.resize_crop_anchor,
  crop_margins: resize.value.resize_crop_margins,
  max_ratio: resize.value.freefit_max_ratio,
  limit: 24,
}))
const {
  result: previewResult,
  loading: previewLoading,
  run: runPreview,
} = useSizePreview('/api/preprocess/preview', previewParams, msg => { pageError.value = msg })

const formGroups = computed<ParameterGroup[]>(() => {
  const files: Parameter[] = []
  const image: Parameter[] = []
  const text: Parameter[] = []
  const correction: Parameter[] = []
  for (const knob of knobs.value) {
    const group = knob.is_caption_step || knob.section === 'text' ? text : files
    group.push({
      key: knob.key,
      value: values.value[knob.key],
      fieldType: knob.kind,
      isPreprocess: true,
      advanced: knob.key === 'preprocess_path_pattern' || knob.section === 'text',
      label: knob.key === 'source_image_dir' ? app.t('moss.scan.src') : undefined,
    })
  }
  for (const { id, fields } of stages.value) {
    for (const field of fields) {
      const key = field.dest
      const local = app.stageField(id, key)
      const anchor = key === 'resize_crop_anchor'
      const group = id === 'resize' ? image : correction
      group.push({
        key,
        stage: id,
        value: stageValues.value[id][key],
        fieldType: field.kind || field.type,
        advanced: !(anchor || key === 'target_res'),
        nullable: field.default == null,
        levels: key === 'target_res' ? tiers.value : undefined,
        choices: anchor ? cropAnchors.value : field.choices,
        isPreprocess: true,
        choiceLabels: anchor
          ? Object.fromEntries(cropAnchors.value.map(a => [a, app.t('anchor.' + a, local.choices?.[a] || a)]))
          : local.choices,
        label: anchor
          ? app.t('prep.anchor')
          : key === 'target_res'
            ? app.t('prep.tiers')
            : key === 'resize_crop_margins'
              ? app.fieldLabel(key)
              : local.label || field.label,
        help: local.help || app.fieldHelp(key, true) || field.help,
      })
    }
  }
  const options: Parameter[] = [
    {
      key: 'skip_vae',
      value: skipped.value.includes('vae'),
      stage: 'run',
      disabled: reconcile.value,
      label: app.t('editor.skipLatents'),
      help: app.t('prepHelp.skip_vae'),
    },
    {
      key: 'skip_te',
      value: skipped.value.includes('te'),
      stage: 'run',
      disabled: reconcile.value,
      label: app.t('editor.skipText'),
      help: app.t('prepHelp.skip_te'),
    },
    {
      key: 'reconcile',
      value: reconcile.value,
      stage: 'run',
      label: app.t('prep.reconcileLabel'),
      help: app.t('prepHelp.reconcile'),
    },
    {
      key: 'delete',
      value: deleteStale.value,
      stage: 'run',
      disabled: !reconcile.value,
      label: app.t('prep.deleteLabel'),
      help: app.t('prepHelp.delete'),
    },
  ]
  return [
    { name: 'files', title: app.t('group.files'), fields: files },
    { name: 'image', title: app.t('moss.group.cache.image'), fields: image },
    { name: 'text', title: app.t('moss.group.cache.text'), fields: text },
    { name: 'correct', title: app.t('prep.stage.correct'), fields: correction },
    { name: 'options', title: app.t('prep.options'), fields: options },
  ]
})

function editParameter(_: string, field: Parameter, value: any) {
  if (field.stage === 'run') {
    if (field.key === 'reconcile') {
      reconcile.value = Boolean(value)
      if (!reconcile.value) deleteStale.value = false
    } else if (field.key === 'delete') {
      deleteStale.value = reconcile.value && Boolean(value)
    } else if (field.key === 'skip_vae' || field.key === 'skip_te') {
      const step = field.key.slice('skip_'.length)
      skipped.value = value ? [...new Set([...skipped.value, step])] : skipped.value.filter(item => item !== step)
    }
    return
  }
  const target = field.stage ? stageValues.value[field.stage] : values.value
  target[field.key] = value
}

function validPatch(patch: Record<string, any>) {
  function validPart(part: any, current: Record<string, any>) {
    if (!part || Array.isArray(part) || typeof part !== 'object') return false
    return Object.entries(part).every(([key, value]) => {
      if (!Object.hasOwn(current, key)) return false
      if (key === 'target_res') {
        return Array.isArray(value) && value.length > 0 && value.every(n => Number.isInteger(n) && n > 0)
      }
      if (key === 'resize_crop_anchor') return typeof value === 'string' && cropAnchors.value.includes(value)
      if (current[key] === null) return value === null || typeof value === 'string'
      if (Array.isArray(current[key])) return Array.isArray(value) && value.every(n => typeof n === 'number')
      return typeof value === typeof current[key]
    })
  }
  if ('values' in patch && !validPart(patch.values, values.value)) return false
  if (!('stages' in patch)) return true
  return (
    !!patch.stages &&
    typeof patch.stages === 'object' &&
    !Array.isArray(patch.stages) &&
    Object.keys(patch.stages).every(id => Object.hasOwn(stageValues.value, id) && validPart(patch.stages[id], stageValues.value[id]))
  )
}

function applyJson(patch: Record<string, any>) {
  Object.assign(values.value, patch.values)
  for (const [id, edits] of Object.entries(patch.stages ?? {})) Object.assign(stageValues.value[id], edits)
}

async function loadState() {
  loading.value = true
  pageError.value = ''
  try {
    const res = await api.get(`/api/preprocess/state?preset=${encodeURIComponent(app.hardwarePreset)}`)
    scannedSource.value = res.source_dir || res.values?.source_image_dir || 'image_dataset'
    sourceImageCount.value = res.source_image_count ?? 0
    cacheDir.value = res.cache_dir || ''
    cacheCounts.value = res.cache_counts || { latents: 0, te: 0, pe: 0 }
    exportStale.value = Boolean(res.anime_tools_export_stale)
    if (savedJson.value) return
    knobs.value = res.knobs || []
    values.value = { ...(res.values || {}) }
    stages.value = res.stages || []
    const next: Record<string, Record<string, any>> = { resize: {} }
    for (const stage of stages.value) {
      next[stage.id] = { ...stage.defaults, ...stage.values, ...res.stage_values?.[stage.id] }
    }
    const selected = [next.resize.target_res].flat().map(Number).filter(n => n > 0)
    next.resize.target_res = selected.length ? [...new Set(selected)] : [1024]
    next.resize.resize_crop_anchor ||= 'center'
    stageValues.value = next
    cropAnchors.value = res.crop_anchors || ['center']
    savedJson.value = settingsJson.value
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    loading.value = false
  }
}

async function persistSettings() {
  const snapshot = settingsJson.value
  const parsed = JSON.parse(snapshot)
  await api.post('/api/preprocess/save', parsed)
  savedJson.value = snapshot
  return parsed
}

async function saveKnobs() {
  saving.value = true
  pageError.value = ''
  try {
    await persistSettings()
    app.toast(app.t('prep.saved'), 'sage')
    if (!scanCurrent.value) await loadState()
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    saving.value = false
  }
}

function requestRun() {
  if (reconcile.value && deleteStale.value) {
    confirmDeleteStale.value = true
    return
  }
  void runPreprocess()
}

async function runPreprocess(only = '') {
  confirmDeleteStale.value = false
  running.value = true
  pageError.value = ''
  try {
    const options = {
      preset: app.hardwarePreset,
      only,
      skip: reconcile.value ? '' : skipped.value.join(','),
      reconcile: reconcile.value,
      delete: reconcile.value && deleteStale.value,
    }
    const snap = await persistSettings()
    const res = await api.post('/api/preprocess/run', { ...snap, ...options })
    deleteStale.value = false
    const job = only ? `${app.t('nav.prep')} (${only})` : app.t('nav.preprocess')
    app.toast(app.t('queue.queued', undefined, { job, id: res.job_id }), 'sage')
    await daemon.refresh()
    daemon.watchJobLogs(res.job_id)
    app.consoleOpen = true
    if (!scanCurrent.value) await loadState()
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    running.value = false
  }
}

async function runChainTrain() {
  running.value = true
  pageError.value = ''
  try {
    await persistSettings()
    const res = await api.post('/api/anima/train', {
      variant: 'lora',
      preset: app.hardwarePreset,
      chain_preprocess: true,
    })
    app.toast(app.t('queue.queued', undefined, { job: app.t('train.chain'), id: res.job_id }), 'sage')
    await daemon.refresh()
    daemon.watchJobLogs(res.job_id)
    app.consoleOpen = true
    if (!scanCurrent.value) await loadState()
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    running.value = false
  }
}

async function openPreprocessGuide() {
  try {
    const res = await api.get(`/api/explanations/method/preprocess?lang=${app.lang}`)
    app.showExplain(app.t('prep.guide'), res.html, 'method')
  } catch {
    app.toast(app.t('train.noGuide'), 'amber')
  }
}

watch(() => app.lang, () => {
  if (app.explainDrawer.open && app.explainDrawer.source === 'method') void openPreprocessGuide()
})

onMounted(loadState)
</script>

<template>
  <PreprocessPage
    page-key="preprocess"
    :source="source"
    :cache="cacheDir"
    :counts="cacheStats"
    :current="scanCurrent"
    :ready="!!savedJson"
    :loading="loading"
    :saving="saving"
    :running="running"
    :locked="locked"
    :dirty="dirty"
    :error="pageError"
    :run-label="reconcile ? app.t(deleteStale ? 'prep.removeStale' : 'prep.checkStale') : undefined"
    :destructive="deleteStale"
    @guide="openPreprocessGuide"
    @scan="loadState"
    @save="saveKnobs"
    @run="requestRun"
    @dismiss-error="pageError = ''"
  >
    <div v-if="exportStale" class="kg-note waits">
      <i class="kg-i kg-i-warning-alt" />
      <div class="words">
        <b>{{ app.t('prep.stale') }}</b>
        <div class="kg-caption">{{ app.t('prep.export') }}</div>
      </div>
      <div class="kg-acts">
        <RouterLink class="kg-btn small" to="/curation">{{ app.t('prep.open') }}</RouterLink>
      </div>
    </div>

    <ParameterEditor
      :groups="formGroups"
      :busy="busy"
      :lock-form="pendingJson"
      :notice="pendingJson ? app.t('moss.jsonPending') : ''"
      @change="editParameter"
    >
      <template #source>
        <JsonSource
          v-model:pending="pendingJson"
          name="preprocess.json"
          :values="settings"
          :busy="busy"
          :validate="validPatch"
          @apply="applyJson"
        />
      </template>
      <template #actions-image>
        <button
          type="button"
          class="kg-btn quiet small kg-end flush-end"
          :title="app.t('prep.inspect')"
          :aria-busy="previewLoading"
          :disabled="previewLoading"
          @click="runPreview"
        >
          <i class="kg-i kg-i-view" />{{ app.t('prep.runPreview') }}
        </button>
      </template>
      <template #after-image>
        <PreprocessPreview :result="previewResult" :loading="previewLoading" show-tier />
      </template>
    </ParameterEditor>

    <template #secondary>
      <button type="button" class="kg-btn" :disabled="locked" @click="runPreprocess('te')">
        {{ app.t('prep.encodeText') }}
      </button>
      <button type="button" class="kg-btn" :disabled="locked" @click="runChainTrain">
        <i class="kg-i kg-i-flow-stream" />{{ app.t('train.chain') }}
      </button>
    </template>

    <ConfirmDialog
      :open="confirmDeleteStale"
      :title="app.t('prep.confirmDeleteStale')"
      :cancel-label="app.t('common.keep')"
      :confirm-label="app.t('prep.removeStale')"
      destructive
      :busy="running"
      @cancel="confirmDeleteStale = false"
      @confirm="runPreprocess()"
    >
      <p class="kg-muted">{{ app.t('prepHelp.delete') }}</p>
    </ConfirmDialog>
  </PreprocessPage>
</template>
