import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { defineStore, storeToRefs } from 'pinia'
import { api } from '@/api/client'
import { stages, type LineField, type LineStage } from '@/utils/lineGroups'
import { useAppStore } from './app'
import { useDaemonStore } from './daemon'

export interface TestVariant {
  path: string
  multiplier?: number
  label?: string
}

export interface TestImage {
  ref?: string
  ref_label?: string
  cond?: string
  image?: string
  output?: string
  output_label?: string
  caption?: string
  prompt?: string
  seed?: number | null
  variants?: TestVariant[]
}

export interface TestRun {
  name: string
  images: TestImage[]
}

type PipelineLine = 'moss' | 'qwen'
type Schemas = Record<LineStage, LineField[]>
type Values = Record<LineStage, Record<string, any>>

function createPipelineStore(line: PipelineLine) {
  const endpoint = line === 'moss' ? '/api/moss/t2i' : '/api/qwen'
  const lineLabel = line === 'moss' ? 'MOSS' : 'Qwen'

  return defineStore(line, () => {
    const app = useAppStore()
    const daemon = useDaemonStore()

    const schemas = ref<Schemas>({ cache: [], train: [], test: [] })
    const values = ref<Values>({ cache: {}, train: {}, test: {} })
    const pendingJson = ref(false)
    const saved = ref<Partial<Record<LineStage, string>>>({})
    const drafts = ref<Partial<Record<LineStage, { text: string; baseline: string }>>>({})

    const ready = ref(false)
    const loading = ref(false)
    const saving = ref(false)
    const running = ref(false)
    const applying = ref(false)
    const enqueue = ref(false)
    const pageError = ref('')
    const busy = computed(() => saving.value || running.value || applying.value || loading.value)
    const locked = computed(() => busy.value || pendingJson.value || !ready.value)

    const recipes = ref<Array<{ key: string; config: string }>>([])
    const activeRecipe = ref('lora')
    const recipePatch = ref<Record<string, unknown>>()
    const teacherNeeded = ref(false)
    const modelReady = ref(true)
    const modelDirResolved = ref('')
    const scanInfo = ref<Record<string, number>>({})
    const scanned = ref({ src: '', out: '' })
    const scanCurrent = computed(
      () => scanned.value.src === values.value.cache.src && scanned.value.out === values.value.cache.out,
    )
    const testRuns = ref<TestRun[]>([])

    const changedStages = computed(() =>
      stages.filter(
        stage => saved.value[stage] !== undefined && saved.value[stage] !== JSON.stringify(values.value[stage]),
      ),
    )
    const dirty = computed(() => pendingJson.value || changedStages.value.length > 0)

    function markSaved(snapshot: Values) {
      for (const stage of stages) saved.value[stage] = JSON.stringify(snapshot[stage])
    }

    const presetId = computed(() =>
      line === 'moss' ? app.mossHardwarePreset : app.qwenHardwarePreset,
    )
    const preset = computed(() =>
      (app.presetsByLine[line] || []).find(item => item.id === presetId.value),
    )
    const presetLabel = computed(() =>
      preset.value ? app.presetLabel(preset.value) : presetId.value,
    )
    const presetDescription = computed(() =>
      preset.value ? app.presetDescription(preset.value) : undefined,
    )
    const presetValues = computed(() => preset.value?.values ?? {})

    function applyPreset() {
      const patch = presetValues.value
      for (const stage of stages) {
        for (const { name } of schemas.value[stage]) {
          if (Object.hasOwn(patch, name)) values.value[stage][name] = patch[name]
        }
      }
      if (line === 'moss' && patch.int8 && schemas.value.test.some(f => f.name === 'int8')) {
        const test = values.value.test
        test.int8 = patch.int8 === 'off' ? 'off' : 'on'
        if (test.int8 === 'on' && 'blocks_to_swap' in test) test.blocks_to_swap = 0
      }
    }

    function initialize(nextSchemas: Schemas, nextValues: Values) {
      schemas.value = nextSchemas
      values.value = nextValues
      applyPreset()
      markSaved(values.value)
    }

    watch([presetId, preset], ([id], [previous, previousPreset]) => {
      const initialPreset = !previousPreset && !dirty.value
      applyPreset()
      if (initialPreset && saved.value.train !== undefined) markSaved(values.value)
      if (id !== previous && preset.value) {
        app.toast(app.t('moss.presetApplied', undefined, { name: presetLabel.value }), 'sage')
      }
    })

    let request = 0
    async function loadState(stage: LineStage) {
      const id = ++request
      loading.value = !ready.value
      pageError.value = ''
      try {
        const res = await api.get(`${endpoint}/state`)
        if (id !== request || !res.schemas || !res.values) return
        if (!ready.value) {
          initialize(res.schemas, res.values)
          activeRecipe.value = res.active_recipe || 'lora'
          recipes.value = res.recipes || []
          teacherNeeded.value = Boolean(res.teacher_cache_needed)
          ready.value = true
        }
        if ('model_ready' in res) modelReady.value = Boolean(res.model_ready)
        if ('model_dir_resolved' in res) modelDirResolved.value = String(res.model_dir_resolved || '')
        scanned.value = { src: res.values.cache.src, out: res.values.cache.out }
        scanInfo.value = res.scan || {}
        testRuns.value = res.test_runs || []
        if (line === 'moss' && scanCurrent.value && values.value.train.distill === res.values.train.distill) {
          teacherNeeded.value = Boolean(res.teacher_cache_needed)
        }
        if (line === 'moss' && stage === 'train' && !recipePatch.value && !applying.value) {
          const key = activeRecipe.value
          const result = await fetchRecipe(key)
          if (key === activeRecipe.value && !recipePatch.value) recipePatch.value = result.patch || {}
        }
      } catch (err: any) {
        if (id === request) pageError.value = err.message || app.t('train.loadError')
      } finally {
        if (id === request) loading.value = false
      }
    }

    function fetchRecipe(recipe: string) {
      return api.post('/api/moss/t2i/recipe', { recipe, train: values.value.train, cache: values.value.cache })
    }

    async function selectRecipe(key: string) {
      if (line !== 'moss') return
      applying.value = true
      pageError.value = ''
      try {
        const res = await fetchRecipe(key)
        if ('teacher_cache_needed' in res) teacherNeeded.value = Boolean(res.teacher_cache_needed)
        activeRecipe.value = key
        recipePatch.value = res.patch || {}
        for (const [name, value] of Object.entries(res.patch || {})) {
          if (name !== 'algo') values.value.train[name] = value
        }
        const label = key === 'lora' ? app.t('editor.standard') : app.t('moss.recipe.' + key, key)
        app.toast(app.t('moss.applied', undefined, { key: label }), 'sage')
      } catch (err: any) {
        pageError.value = err.message
      } finally {
        applying.value = false
      }
    }

    async function persist() {
      const snapshot = JSON.parse(JSON.stringify(values.value))
      await api.post(`${endpoint}/save`, snapshot)
      markSaved(snapshot)
      return snapshot
    }

    async function save() {
      saving.value = true
      pageError.value = ''
      try {
        await persist()
        app.toast(app.t('moss.saved'), 'sage')
        if (!scanCurrent.value) await loadState('cache')
      } catch (err: any) {
        pageError.value = err.message
      } finally {
        saving.value = false
      }
    }

    function isDistilling(mode: unknown) {
      return !['', 'off', 'false', 'none'].includes(String(mode || '').trim().toLowerCase())
    }
    const distillEnabled = computed(() => line === 'moss' && isDistilling(values.value.train.distill))

    async function runAction(
      action: LineStage | 'chain' | 'encode_text',
      schedule?: string | null,
    ) {
      running.value = true
      pageError.value = ''
      try {
        const snapshot = await persist()
        const train = { ...snapshot.train }
        if (line === 'moss' && !isDistilling(train.distill)) delete train.distill
        const cache = action === 'encode_text'
          ? { ...snapshot.cache, skip_latents: true, skip_text: false }
          : snapshot.cache
        const apiAction = action === 'encode_text' ? 'cache' : action
        const res = await api.post(`${endpoint}/run`, {
          action: apiAction,
          ...snapshot,
          cache,
          train,
          ...(schedule !== undefined && { start: null, not_before: schedule }),
        })
        enqueue.value = false
        const ids = (res.jobs || []).map((j: { job_id: string }) => j.job_id).join(', ')
        const jobTitle = action === 'encode_text' ? `${lineLabel} (${app.t('prep.encodeText')})` : lineLabel
        app.toast(app.t('queue.queued', undefined, { job: jobTitle, id: ids }), 'sage')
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

    async function resetStage(stage: LineStage) {
      pageError.value = ''
      try {
        const res = await api.get(`${endpoint}/state`)
        if (res.values?.[stage]) {
          values.value[stage] = { ...res.values[stage] }
          if (stage === 'train') applyPreset()
          markSaved(values.value)
        }
        if (line === 'moss' && stage === 'train') {
          await selectRecipe(activeRecipe.value)
        }
      } catch (err: any) {
        pageError.value = err.message
      }
    }

    function discardStage(stage: LineStage) {
      const snap = saved.value[stage]
      if (snap) {
        try {
          values.value[stage] = JSON.parse(snap)
        } catch {
          // ignore
        }
      }
      drafts.value[stage] = undefined
      pendingJson.value = false
    }

    return {
      schemas,
      values,
      pendingJson,
      changedStages,
      dirty,
      presetLabel,
      presetDescription,
      presetValues,
      drafts,
      ready,
      loading,
      busy,
      locked,
      saving,
      running,
      enqueue,
      pageError,
      recipes,
      activeRecipe,
      recipePatch,
      teacherNeeded,
      distillEnabled,
      modelReady,
      modelDirResolved,
      scanCurrent,
      scanInfo,
      testRuns,
      loadState,
      selectRecipe,
      resetStage,
      discardStage,
      save,
      runAction,
    }
  })
}

export const useMossStore = createPipelineStore('moss')
export const useQwenStore = createPipelineStore('qwen')

function useLinePage(line: PipelineLine, stage: LineStage) {
  const store = line === 'moss' ? useMossStore() : useQwenStore()
  const daemon = useDaemonStore()
  const app = useAppStore()
  const refresh = () => store.loadState(stage)

  onMounted(() => {
    store.pendingJson = Boolean(store.drafts[stage])
    void refresh()
  })
  watch(() => daemon.activeJobId, (current, previous) => {
    if (previous && previous !== current) void refresh()
  })
  onUnmounted(() => {
    store.pendingJson = false
    store.enqueue = false
  })

  const dirty = computed(() => store.pendingJson || store.changedStages.includes(stage))
  const sharedChanges = computed(() => {
    const titles = { train: 'nav.config', cache: 'nav.preprocess', test: 'nav.mossTest' }
    const others = store.changedStages.filter(key => key !== stage).map(key => app.t(titles[key]))
    return others.length ? app.t('editor.alsoSaving', undefined, { pages: others.join(' / ') }) : ''
  })

  return {
    ...storeToRefs(store),
    dirty,
    sharedChanges,
    refresh,
    save: store.save,
    runAction: store.runAction,
    selectRecipe: store.selectRecipe,
    resetStage: store.resetStage,
    discardStage: () => store.discardStage(stage),
  }
}

export function useMossPage(stage: LineStage) {
  return useLinePage('moss', stage)
}

export function useQwenPage(stage: LineStage) {
  return useLinePage('qwen', stage)
}
