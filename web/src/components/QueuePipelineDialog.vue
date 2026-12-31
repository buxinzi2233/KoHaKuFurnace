<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { api } from '@/api/client'
import { useAppStore, type ModelMode } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import InlineError from './InlineError.vue'
import KgDialog from './KgDialog.vue'
import PathInput from './PathInput.vue'
import QueueSchedule from './QueueSchedule.vue'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; queued: [] }>()
const app = useAppStore()
const daemon = useDaemonStore()
const busy = ref(false)
const line = ref<ModelMode>(app.modelMode)
const presets = reactive<Record<ModelMode, string>>({
  anima: app.hardwarePreset,
  moss: app.mossHardwarePreset,
  qwen: app.qwenHardwarePreset,
})
const selectedPreset = computed(() => app.presetsByLine[line.value].find(p => p.id === presets[line.value]))
const variants = ref<{ name: string; label: string }[]>([])
const recipes = ref<string[]>([])
const qwenAlgos = ref<string[]>([])
const variant = ref('')
const recipe = ref('')
const qwenAlgo = ref('lora')
const paths = reactive({ path_scope: '', output_name: '', src: '', cache: '', output: '' })
const fields = computed(() => line.value === 'anima'
  ? ['path_scope', 'output_name'] as const : ['src', 'cache', 'output'] as const)
const chain = reactive<Record<ModelMode, boolean>>({ anima: true, moss: true, qwen: true })
const time = ref('')
const hold = ref(false)
const error = ref('')

const lineTitle = (mode: ModelMode) => mode === 'anima' ? 'Anima' : mode === 'qwen' ? 'Qwen-Image-2.1' : 'MOSS-Image'

async function loadVariants() {
  const data = await api.get('/api/anima/variants')
  const items = new Map<string, string>()
  for (const r of data.recipes || []) {
    // Plain recipes can use the saved variant directly. Distinct recipes on a common
    // base need their own ID to preserve their overrides.
    const name = Object.keys(r.overrides || {}).length ? r.id : r.base_variant || r.id
    items.set(name, app.t('recipe.' + r.id, r.id))
  }
  const families: Record<string, { name: string; label: string }[]> = data.families || {}
  for (const v of Object.values(families).flat()) {
    if (!items.has(v.name)) items.set(v.name, v.label || v.name)
  }
  variants.value = Array.from(items, ([name, label]) => ({ name, label }))
  variant.value = variants.value[0]?.name || ''
}

async function loadRecipes() {
  const data = await api.get('/api/moss/t2i/state')
  recipes.value = (data.recipes || []).map((r: { key: string }) => r.key)
  recipe.value = recipes.value.includes(data.active_recipe) ? data.active_recipe : recipes.value[0] || ''
}

async function loadQwen() {
  const data = await api.get('/api/qwen/state')
  const algoField = (data.schemas?.train || []).find((f: { name: string }) => f.name === 'algo')
  qwenAlgos.value = algoField?.choices?.length ? algoField.choices : ['lora', 'lokr', 'loha']
  const current = data.values?.train?.algo
  qwenAlgo.value = qwenAlgos.value.includes(current) ? current : qwenAlgos.value[0] || 'lora'
}

watch(() => props.open, open => {
  if (!open) return
  line.value = app.modelMode
  presets.anima = app.hardwarePreset
  presets.moss = app.mossHardwarePreset
  presets.qwen = app.qwenHardwarePreset
  for (const mode of ['anima', 'moss', 'qwen'] as const) {
    const options = app.presetsByLine[mode]
    if (!options.some(p => p.id === presets[mode])) presets[mode] = options[0]?.id || ''
  }
}, { immediate: true })

watch([() => props.open, line], async ([open, mode]) => {
  if (!open) return
  error.value = ''
  try {
    if (mode === 'anima' && !variants.value.length) await loadVariants()
    if (mode === 'moss' && !recipes.value.length) await loadRecipes()
    if (mode === 'qwen' && !qwenAlgos.value.length) await loadQwen()
  } catch (err: any) {
    if (mode === line.value) error.value = err.message
  }
}, { immediate: true })

function onPathPick(key: keyof typeof paths, path: string) {
  paths[key] = key === 'path_scope' ? path.replace(/^image_dataset(?:\/|$)/, '') : path
}

const canSubmit = computed(() => {
  if (busy.value) return false
  if (line.value === 'anima') return !!variant.value
  if (line.value === 'moss') return !!recipe.value
  return !!qwenAlgo.value
})

async function submit() {
  if (!canSubmit.value) return
  busy.value = true
  error.value = ''
  const mode = line.value
  try {
    const body = mode === 'anima'
      ? {
          line: mode, preset: presets.anima || undefined,
          start: hold.value ? false : null, not_before: time.value || null,
          variant: variant.value, path_scope: paths.path_scope, output_name: paths.output_name,
          chain_preprocess: chain.anima,
        }
      : mode === 'qwen'
        ? {
            line: mode, preset: presets.qwen || undefined,
            start: hold.value ? false : null, not_before: time.value || null,
            algo: qwenAlgo.value, src: paths.src, cache: paths.cache, output: paths.output,
            chain_cache: chain.qwen,
          }
        : {
            line: mode, preset: presets.moss || undefined,
            start: hold.value ? false : null, not_before: time.value || null,
            recipe: recipe.value, src: paths.src, cache: paths.cache, output: paths.output,
            chain_cache: chain.moss,
          }
    const result = await api.post('/api/daemon/enqueue-pipeline', body)
    const id = result.job_id || (result.jobs || []).map((job: { job_id: string }) => job.job_id).join(', ')
    app.toast(app.t('queue.queued', undefined, { job: lineTitle(mode), id }), 'sage')
    emit('queued')
    emit('close')
    await daemon.refresh()
  } catch (err: any) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <KgDialog :open="open" :title="app.t('queue.pipelineNew')" wide="42rem" @close="!busy && emit('close')">
    <div class="kg-seg" role="group" :aria-label="app.t('queue.pipelineLine')">
      <button v-for="mode in (['anima', 'moss', 'qwen'] as const)" :key="mode" type="button"
        :aria-pressed="line === mode" :disabled="busy" @click="line = mode">
        {{ lineTitle(mode) }}
      </button>
    </div>

    <div class="kg-form two">
      <label v-if="line === 'anima'" class="kg-field">
        <span>{{ app.t('train.variant') }}</span>
        <select v-model="variant" name="variant" class="kg-input">
          <option v-for="v in variants" :key="v.name" :value="v.name">{{ v.label }}</option>
        </select>
      </label>
      <label v-else-if="line === 'moss'" class="kg-field">
        <span>{{ app.t('moss.recipe') }}</span>
        <select v-model="recipe" name="recipe" class="kg-input">
          <option v-for="key in recipes" :key="key" :value="key">{{ app.mossUi('recipe_' + key, key) }}</option>
        </select>
      </label>
      <label v-else class="kg-field">
        <span>{{ app.t('moss.adapter') }}</span>
        <select v-model="qwenAlgo" name="algo" class="kg-input">
          <option v-for="key in qwenAlgos" :key="key" :value="key">{{ app.mossUi('algo_' + key, key) }}</option>
        </select>
      </label>

      <label class="kg-field">
        <span>{{ app.t('nav.preset') }}</span>
        <select v-model="presets[line]" name="preset" class="kg-input"
          :title="selectedPreset ? app.presetDescription(selectedPreset) : undefined">
          <option v-for="p in app.presetsByLine[line]" :key="p.id" :value="p.id" :title="app.presetDescription(p)">
            {{ app.presetLabel(p) }}
          </option>
        </select>
      </label>

      <div v-for="key in fields" :key="key" class="kg-field" :class="{ all: key === 'src' }">
        <label :for="'pipeline-' + key">{{ app.fieldLabel(key) }}</label>
        <input
          v-if="key === 'output_name'"
          :id="'pipeline-' + key"
          v-model.trim="paths[key]"
          class="kg-input mono"
          :name="key"
          :placeholder="app.t('common.default')"
        />
        <PathInput
          v-else
          :id="'pipeline-' + key"
          :name="key"
          :mode="key === 'output' ? 'any' : 'dir'"
          :model-value="paths[key]"
          :browse-value="key === 'path_scope' ? 'image_dataset/' + paths[key] : paths[key]"
          :placeholder="app.t('common.default')"
          @update:model-value="paths[key] = $event.trim()"
          @browse="onPathPick(key, $event)"
        />
      </div>
    </div>

    <QueueSchedule v-model="time" v-model:chain="chain[line]" :line="line" />

    <div class="kg-stack close">
      <label v-for="paused in [false, true]" :key="String(paused)" class="kg-check">
        <input v-model="hold" name="gate" type="radio" :value="paused" />
        <span>{{ app.t(paused ? 'queue.pipelineHold' : 'queue.pipelineAuto') }}</span>
      </label>
    </div>

    <InlineError :message="error" dismissible @dismiss="error = ''" />

    <template #footer>
      <div class="kg-acts end stack" style="width: 100%">
        <button type="button" class="kg-btn" :disabled="busy" @click="emit('close')">{{ app.t('common.cancel') }}</button>
        <button type="button" class="kg-btn main" :disabled="!canSubmit" :aria-busy="busy" @click="submit">
          <i class="kg-i kg-i-add" />{{ app.t('queue.pipelineAdd') }}
        </button>
      </div>
    </template>
  </KgDialog>
</template>
