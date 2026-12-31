<script setup lang="ts">
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import InlineError from '@/components/InlineError.vue'
import KgDialog from '@/components/KgDialog.vue'
import MethodPicker from '@/components/MethodPicker.vue'
import ParameterEditor from '@/components/ParameterEditor.vue'
import QuickQueueDialog from '@/components/QuickQueueDialog.vue'
import SourceEditor from '@/components/SourceEditor.vue'
import TrainingActions from '@/components/TrainingActions.vue'
import TrainingMethods from '@/components/TrainingMethods.vue'
import {
  orderTrainingFields,
  resolutionLevels,
  trainingAdvanced,
  type EditorMode,
  type Parameter,
  type ParameterGroup,
} from '@/utils/parameters'
import { useUnsavedGuard } from '@/utils/useUnsavedGuard'
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'

const props = defineProps<{ controlOnly?: boolean; experimentalOnly?: boolean }>()

interface VariantEntry {
  name: string
  label: string
}

interface Recipe {
  id: string
  base_variant: string
  overrides: Record<string, unknown>
}

interface Section {
  name: string
  fields: Array<{ key: string; value: any; comment: string; advanced?: boolean }>
}

const groups = ['lora', 'custom'] as const
type Group = typeof groups[number] | 'control' | 'experimental'
const recipeOrder = [
  'lora_standard', 'tlora', 'hydralora_global', 'hydralora_per_layer',
  'lora_repa_adaln', 'lora_sigma_lowres',
]
const app = useAppStore()
const daemon = useDaemonStore()
const selectedPreset = computed(() => app.presetsByLine.anima.find(p => p.id === app.hardwarePreset))

const presetLabel = computed(() => selectedPreset.value
  ? app.presetLabel(selectedPreset.value)
  : app.t('preset.' + app.hardwarePreset, app.hardwarePreset || app.t('common.default')))

const loading = ref(true)
const saving = ref(false)
const cloning = ref(false)
const submitting = ref(false)
const syncingSource = ref(false)
const dirty = ref(false)
const pageError = ref('')
const tomlError = ref('')

const recipes = ref<Recipe[]>([])
const families = ref<Record<string, VariantEntry[]>>({})
const tasks = ref<Array<{ name: string }>>([])
const group = ref<Group>(props.controlOnly ? 'control' : props.experimentalOnly ? 'experimental' : 'lora')
const method = ref(props.controlOnly ? 'easycontrol' : props.experimentalOnly ? 'soup' : 'lora_standard')
const enqueue = ref(false)
const recipe = computed(() => recipes.value.find(r => r.id === method.value))
const activeVariant = computed(() => recipe.value?.base_variant || method.value)
const isCustom = computed(() => method.value.startsWith('custom/'))
const isTask = computed(() => group.value === 'control' && method.value !== 'easycontrol')
const pairDescription = computed(() => isTask.value
  ? app.t('easy.pairing', undefined, { task: app.t('task.' + method.value, method.value) })
  : app.t('easy.description'))
const sectionUrl = computed(() => {
  if (isTask.value) return '/api/anima/easycontrol/tasks/' + encodeURIComponent(method.value)
  if (method.value === 'turbo' || method.value === 'soup') return '/api/toolkits/sectioned/' + method.value
  return ''
})

const methods = computed(() => {
  const custom = Object.values(families.value).flat().filter(v => v.name.startsWith('custom/'))
  return {
    lora: recipes.value.map(r => ({ name: r.id, label: app.t('recipe.' + r.id, r.id) })),
    control: [
      { name: 'easycontrol', label: app.t('train.easycontrol'), description: app.t('easy.description') },
      ...tasks.value.map(({ name }) => ({
        name,
        label: app.t('task.' + name, name),
        description: app.t('taskDesc.' + name, ''),
      })),
    ],
    experimental: [
      { name: 'turbo', label: app.t('train.turbo'), description: app.t('exp.desc.turbo', '') },
      { name: 'soup', label: app.t('soup.overviewTitle'), description: app.t('exp.desc.soup', '') },
    ],
    custom: [...new Map(custom.map(v => [v.name, v])).values()],
  }
})
const methodOptions = computed(() =>
  methods.value[group.value].map((item: { name: string; label: string; description?: string }) => ({
    key: item.name,
    label: item.label,
    description: item.description,
  })),
)
const hasCustomVariants = computed(() => methods.value.custom.length > 0 || group.value === 'custom')
const busy = computed(() => saving.value || submitting.value || cloning.value || syncingSource.value)
const modeTab = ref<EditorMode>('basic')

// Standard variant config state
const configPath = ref('')
const ready = computed(() => !!configPath.value && !loading.value)
const mergedValues = ref<Record<string, any>>({})
const origins = ref<Record<string, string>>({})
const basicGroups = ref<Record<string, Record<string, any>>>({})
const advancedGroups = ref<Record<string, Record<string, any>>>({})
const fieldOrder = ref<Record<string, number>>({})
const groupOrder = ref<string[]>([])
const rawToml = ref('')
const sourceDirty = ref(false)
const lintIssues = ref<Array<{ source: string; key: string; message: string }>>([])

const sections = ref<Section[]>([])
const controlAdvanced = ref(new Set<string>())
const soup = ref({ path_pattern: '', name: '', no_uncond: false, resume: false, dry_run: false, ft_args: '' })
const deleteDialog = ref(false)

// Dialogs
const cloneDialog = ref(false)
const cloneName = ref('')
const cloneLabel = ref('')
const cloneError = ref('')

const preflightDialog = ref(false)
const preflightData = ref<any>(null)
const pendingChain = ref(false)

useUnsavedGuard(dirty, {
  onDiscard: () => {
    dirty.value = false
    sourceDirty.value = false
  },
})

async function loadVariants() {
  const res = await api.get('/api/anima/variants')
  families.value = res.families || {}
  recipes.value = (res.recipes || []).sort((a: Recipe, b: Recipe) =>
    recipeOrder.indexOf(a.id) - recipeOrder.indexOf(b.id))
  tasks.value = res.easycontrol_tasks || []
  if (res.all_preset_details?.length) app.allPresetDetails = res.all_preset_details
}

function selectMethod(nextGroup: Group, name = methods.value[nextGroup][0]?.name || '') {
  if (busy.value || (group.value === nextGroup && method.value === name && ready.value)) return
  group.value = nextGroup
  method.value = name
  void loadConfig()
}

const adapters = computed(() => {
  const labels: Record<string, string> = { lora: 'LoRA', tlora: 'T-LoRA', hydralora: 'HydraLoRA' }
  const available = new Set(recipes.value.map(item => item.base_variant))
  return Object.entries(labels)
    .filter(([key]) => available.has(key))
    .map(([key, label]) => ({
      key,
      label,
      description: app.t('adapter.desc.' + key, ''),
    }))
})
const adapterHint = computed(() => app.t('adapter.desc.' + activeVariant.value, ''))
const recipeHint = computed(() => app.t('recipe.desc.' + method.value, ''))
const recipeOptions = computed(() =>
  recipes.value
    .filter(item => item.base_variant === activeVariant.value)
    .map(({ id }) => ({
      key: id,
      label: ['lora_standard', 'tlora'].includes(id)
        ? app.t('editor.standard')
        : app.t('editor.' + id, app.t('recipe.' + id, id)),
      description: app.t('recipe.desc.' + id, ''),
    })),
)
const activeLabel = computed(() => methods.value[group.value].find(item => item.name === method.value)?.label ?? method.value)
const selectionHint = computed(() => {
  if (group.value === 'control') {
    const desc = app.t('taskDesc.' + method.value, '')
    return isTask.value ? [desc, pairDescription.value].filter(Boolean).join(' ') : desc || pairDescription.value
  }
  if (group.value === 'experimental') return app.t('exp.desc.' + method.value, '')
  return ''
})

function selectAdapter(name: string) {
  const first = recipes.value.find(item => item.base_variant === name)
  if (first) selectMethod('lora', first.id)
}

function applyConfig(res: Record<string, any>) {
  mergedValues.value = { ...(res.merged || {}) }
  origins.value = res.origins || {}
  basicGroups.value = res.basic_groups || {}
  advancedGroups.value = res.advanced_groups || {}
  fieldOrder.value = res.field_order || {}
  groupOrder.value = res.group_order || []
  rawToml.value = res.raw_toml || ''
  lintIssues.value = res.lint_issues || []
}

let requestId = 0
async function loadConfig() {
  const id = ++requestId
  configPath.value = ''
  dirty.value = false
  sourceDirty.value = false
  pageError.value = ''
  tomlError.value = ''
  modeTab.value = 'basic'
  lintIssues.value = []
  loading.value = !!method.value
  if (!method.value) return
  try {
    const preset = encodeURIComponent(app.hardwarePreset)
    const res = await api.get(sectionUrl.value || `/api/anima/config/${activeVariant.value}?preset=${preset}`)
    if (id !== requestId) return
    configPath.value = res.path || (method.value === 'soup' ? 'configs/soup/soup.toml' : '')
    if (sectionUrl.value) {
      sections.value = res.sections || []
      rawToml.value = res.raw_toml || ''
      if (method.value === 'soup') syncSoupFromSections()
      return
    }
    applyConfig(res)
    if (group.value === 'control') {
      controlAdvanced.value = new Set(Object.values(advancedGroups.value).flatMap(fields => Object.keys(fields)))
    }
    for (const [key, value] of Object.entries(recipe.value?.overrides || {})) {
      if (mergedValues.value[key] === value) continue
      mergedValues.value[key] = value
      origins.value[key] = 'recipe'
      dirty.value = true
    }
  } catch (err: any) {
    if (id === requestId) pageError.value = err.message || app.t('train.loadError')
  } finally {
    if (id === requestId) loading.value = false
  }
}

// Bidirectional in-memory TOML <-> Form sync so switching tabs never forces writing disk first.
async function onModeChange(next: EditorMode) {
  const prev = modeTab.value
  if (next === prev) return
  if (sectionUrl.value) {
    modeTab.value = next
    return
  }
  tomlError.value = ''
  if (next === 'source' && dirty.value && !sourceDirty.value) {
    syncingSource.value = true
    try {
      const res = await api.post(`/api/anima/config/${activeVariant.value}/sync-source`, {
        direction: 'form_to_toml',
        preset: app.hardwarePreset,
        values: mergedValues.value,
      })
      rawToml.value = res.raw_toml || rawToml.value
      modeTab.value = next
    } catch (err: any) {
      pageError.value = err.message
    } finally {
      syncingSource.value = false
    }
    return
  }
  if (prev === 'source' && next !== 'source' && sourceDirty.value) {
    syncingSource.value = true
    try {
      const res = await api.post(`/api/anima/config/${activeVariant.value}/sync-source`, {
        direction: 'toml_to_form',
        preset: app.hardwarePreset,
        raw_toml: rawToml.value,
      })
      mergedValues.value = { ...(res.merged || {}) }
      origins.value = res.origins || {}
      basicGroups.value = res.basic_groups || {}
      advancedGroups.value = res.advanced_groups || {}
      sourceDirty.value = false
      modeTab.value = next
    } catch (err: any) {
      tomlError.value = err.message
    } finally {
      syncingSource.value = false
    }
    return
  }
  modeTab.value = next
}

function updateField(key: string, val: any) {
  const values = mergedValues.value
  values[key] = val
  if (key === 'validation_split_num') values.use_valid = Number(val) > 0
  if (key === 'use_valid') {
    if (!val) values.validation_split_num = 0
    else if (Number(values.validation_split_num || 0) <= 0) values.validation_split_num = 16
  }
  dirty.value = true
  sourceDirty.value = false
}

const sharedGroups: Record<string, string> = {
  Architecture: 'network', Paths: 'files', Training: 'training', Samples: 'sampling', Performance: 'engine',
}

function syncSoupFromSections() {
  let pattern = ''
  let noUncond = false
  for (const section of sections.value) {
    for (const field of section.fields) {
      if (section.name === '' && field.key === 'path_pattern' && typeof field.value === 'string') {
        pattern = field.value
      }
      if (section.name === 'soup' && field.key === 'no_uncond') {
        noUncond = Boolean(field.value)
      }
    }
  }
  soup.value.path_pattern = pattern
  soup.value.no_uncond = noUncond
}

watch(() => [soup.value.path_pattern, soup.value.no_uncond] as const, ([pattern, noUncond]) => {
  if (method.value !== 'soup' || !sections.value.length) return
  let changed = false
  for (const section of sections.value) {
    for (const field of section.fields) {
      if (section.name === '' && field.key === 'path_pattern' && field.value !== pattern) {
        field.value = pattern
        changed = true
      }
      if (section.name === 'soup' && field.key === 'no_uncond' && Boolean(field.value) !== noUncond) {
        field.value = noUncond
        changed = true
      }
    }
  }
  if (changed) dirty.value = true
})

function sectionedGroups(): ParameterGroup[] {
  const result = new Map<string, ParameterGroup>()
  const first = ['soup_target', 'network', 'files', 'training', 'sampling', 'engine']

  // Integrate SoupTarget cleanly as the first ParameterEditor group instead of a separate card
  // that pushes the editor below the fold.
  if (method.value === 'soup') {
    result.set('soup_target', {
      name: 'soup_target',
      title: app.t('soup.runTitle'),
      fields: [
        {
          key: 'path_pattern',
          stage: 'soup_ui',
          label: app.t('soup.pattern'),
          value: soup.value.path_pattern,
          help: app.t('soup.patternHint'),
          mono: true,
          browseMode: 'dir',
        },
        {
          key: 'name',
          stage: 'soup_ui',
          label: app.t('soup.name'),
          value: soup.value.name,
          help: app.t('soup.nameHint'),
          mono: true,
        },
        {
          key: 'no_uncond',
          stage: 'soup_ui',
          label: app.t('soup.noUncond'),
          value: soup.value.no_uncond,
          fieldType: 'bool',
        },
        {
          key: 'resume',
          stage: 'soup_ui',
          label: app.t('soup.resume'),
          value: soup.value.resume,
          fieldType: 'bool',
        },
        {
          key: 'dry_run',
          stage: 'soup_ui',
          label: app.t('soup.dryRun'),
          value: soup.value.dry_run,
          fieldType: 'bool',
          advanced: true,
        },
        {
          key: 'ft_args',
          stage: 'soup_ui',
          label: app.t('soup.ftArgs'),
          value: soup.value.ft_args,
          mono: true,
          advanced: true,
        },
      ],
    })
  }

  for (const section of sections.value) {
    for (const field of section.fields) {
      const key = field.key
      if (method.value === 'soup' && (
        (section.name === '' && key === 'path_pattern') ||
        (section.name === 'soup' && key === 'no_uncond')
      )) continue
      let name = section.name
      let advanced = field.advanced ?? false
      if ((isTask.value && name === 'training') || (method.value === 'soup' && !name)) {
        if (['network_dim', 'network_alpha', 'network_args', 'down_init'].includes(key)) name = 'network'
        else if (['path_pattern', 'output_name'].includes(key)) name = 'files'
        else if (key === 'target_res') name = 'image'
        else if (['blocks_to_swap', 'gradient_checkpointing', 'int8'].includes(key)) name = 'engine'
        else name = 'training'
        advanced = trainingAdvanced(key, field.advanced ?? (isTask.value && controlAdvanced.value.has(key)))
      }
      if (isTask.value && ['variant', 'general'].includes(name)) advanced = true
      if (!name && key === 'datasets') {
        name = 'Dataset'
        advanced = true
      }
      const title = name === 'image'
        ? app.t('moss.group.cache.image')
        : name ? app.t('group.' + name, name) : app.t('train.general')
      if (!result.has(name)) result.set(name, { name, title, fields: [] })
      result.get(name)!.fields.push({
        key,
        value: field.value,
        help: app.fieldHelp(key) || field.comment,
        advanced,
        stage: section.name,
        levels: key === 'target_res' && Array.isArray(field.value) ? resolutionLevels(field.value) : undefined,
      })
    }
  }
  const priority = (g: ParameterGroup) => first.includes(g.name) ? first.indexOf(g.name) : first.length
  return [...result.values()]
    .sort((a, b) => priority(a) - priority(b))
    .map(g => ({ ...g, fields: g.name === 'soup_target' ? g.fields : orderTrainingFields(g.fields) }))
}

// Show origin badge ONLY for genuine overrides (preset / active recipe), eliminating the
// 85% noisy purple "method" badge wall inherited from PySide6 config_io coloring.
function visibleOrigin(key: string) {
  const origin = origins.value[key]
  if (origin === 'preset' || origin === 'recipe') return origin
  return ''
}

const formGroups = computed<ParameterGroup[]>(() => {
  if (sectionUrl.value) return sectionedGroups()
  const int8Choices = ['', 'fwd', 'full', 'stream']
  const int8Labels: Record<string, string> = {
    '': app.t('common.disabled'), fwd: 'fwd', full: 'full', stream: 'stream',
  }
  return groupOrder.value.map(name => {
    const basic = basicGroups.value[name] || {}
    const keys = Object.keys({ ...basic, ...advancedGroups.value[name] })
      .sort((a, b) => (fieldOrder.value[a] ?? 100) - (fieldOrder.value[b] ?? 100))
    return {
      name,
      title: app.t('group.' + (sharedGroups[name] ?? name), name),
      fields: orderTrainingFields(keys.map(key => ({
        key,
        value: mergedValues.value[key],
        origin: visibleOrigin(key),
        advanced: trainingAdvanced(key, !Object.hasOwn(basic, key)),
        ...(key === 'int8' ? { choices: int8Choices, choiceLabels: int8Labels } : {}),
      }))),
    }
  })
})

function editParameter(_: string, field: Parameter, value: any) {
  if (field.stage === 'soup_ui') {
    if (field.key === 'path_pattern') {
      const cleaned = String(value || '').replace(/^image_dataset(?:\/|$)/, '').replace(/\/+$/, '')
      soup.value.path_pattern = cleaned && !cleaned.includes('*') && cleaned.includes('/') ? `${cleaned}/*` : cleaned
    } else {
      ;(soup.value as Record<string, any>)[field.key] = value
    }
    dirty.value = true
    return
  }
  if (!sectionUrl.value) return updateField(field.key, value)
  const entry = sections.value.find(section => section.name === field.stage)?.fields.find(f => f.key === field.key)
  if (entry) entry.value = value
  dirty.value = true
}

function saveForm(variant: string) {
  return api.post(`/api/anima/config/${variant}/save`, {
    preset: app.hardwarePreset,
    values: mergedValues.value,
  })
}

async function saveConfig() {
  if (!ready.value || saving.value) return false
  saving.value = true
  pageError.value = ''
  tomlError.value = ''
  try {
    const raw = modeTab.value === 'source'
    if (sectionUrl.value) {
      const res = await api.post(
        sectionUrl.value + '/save',
        raw ? { raw_toml: rawToml.value } : { sections: sections.value },
      )
      sections.value = res.sections
      rawToml.value = res.raw_toml
    } else {
      const res = raw
        ? await api.post(`/api/anima/config/${activeVariant.value}/toml`, {
            raw_toml: rawToml.value, preset: app.hardwarePreset,
          })
        : await saveForm(activeVariant.value)
      applyConfig(res)
    }
    dirty.value = false
    sourceDirty.value = false
    app.toast(app.t('train.saved'), 'sage')
    return true
  } catch (err: any) {
    const msg = err.message || app.t('train.saveError')
    if (modeTab.value === 'source') tomlError.value = msg
    else pageError.value = msg
    return false
  } finally {
    saving.value = false
  }
}

async function cleanUnknownKeys() {
  pageError.value = ''
  try {
    const res = await api.post(
      `/api/anima/config/${activeVariant.value}/clean-keys?preset=${encodeURIComponent(app.hardwarePreset)}`,
    )
    lintIssues.value = res.lint_issues || []
    rawToml.value = res.raw_toml || ''
    app.toast(app.t('train.cleaned', undefined, { count: res.removed?.length || 0 }), 'sage')
  } catch (err: any) {
    pageError.value = err.message
  }
}

let guideReqId = 0
async function openMethodGuide() {
  const reqId = ++guideReqId
  const guideKey = method.value === 'soup'
    ? 'soup'
    : method.value === 'turbo'
      ? 'turbo'
      : isTask.value ? 'easycontrol' : activeVariant.value
  const titleName = group.value === 'lora' && recipe.value && !['lora_standard', 'tlora'].includes(method.value)
    ? `${activeVariant.value} — ${app.t('recipe.' + method.value, method.value)}`
    : group.value === 'control' ? activeLabel.value : guideKey
  let lead = ''
  if (group.value === 'lora' && recipe.value) {
    const rdesc = app.t('recipe.desc.' + method.value, '')
    if (rdesc) lead = `<p><b>${app.t('editor.recipe')} (${app.t('recipe.' + method.value, method.value)})</b>：${rdesc}</p>`
  } else if (group.value === 'control') {
    const tdesc = app.t('taskDesc.' + method.value, '')
    if (tdesc) lead = `<p><b>${activeLabel.value}</b>：${tdesc}</p>`
  }
  try {
    const res = await api.get(`/api/explanations/method/${guideKey}?lang=${app.lang}`)
    if (reqId !== guideReqId) return
    app.showExplain(app.t('train.methodTitle', undefined, { name: titleName }), lead + (res.html || ''), 'method')
  } catch {
    if (reqId !== guideReqId) return
    if (method.value === 'soup') {
      app.showExplain(
        app.t('soup.overviewTitle'),
        '<p>' + app.t('soup.overview') + '</p><ol>' +
          [1, 2, 3].map(n => '<li>' + app.t('soup.overviewStep' + n) + '</li>').join('') + '</ol>',
        'method',
      )
      return
    }
    app.toast(app.t('train.noGuide'), 'amber')
  }
}

watch([method, activeVariant, group, () => app.lang], () => {
  if (!app.explainDrawer.open) return
  if (app.explainDrawer.source === 'method') void openMethodGuide()
  else app.closeExplain()
})

async function createClone() {
  if (cloning.value || !cloneName.value.trim()) return
  cloning.value = true
  cloneError.value = ''
  try {
    const res = await api.post('/api/anima/variants/clone', {
      source: activeVariant.value || 'lora',
      name: cloneName.value.trim(),
      label: cloneLabel.value.trim() || cloneName.value.trim(),
    })
    families.value = res.families
    cloneDialog.value = false
    cloneName.value = ''
    cloneLabel.value = ''
    group.value = 'custom'
    method.value = res.name
    if (dirty.value) {
      configPath.value = `configs/gui-methods/${res.name}.toml`
      if (!(await saveConfig())) return
    } else {
      await loadConfig()
    }
    app.toast(app.t('train.created', undefined, { name: res.name }))
  } catch (err: any) {
    cloneError.value = err.message
  } finally {
    cloning.value = false
  }
}

async function deleteCustomVariant() {
  if (!isCustom.value || busy.value) return
  const target = activeVariant.value
  saving.value = true
  pageError.value = ''
  try {
    const res = await api.del(`/api/anima/variants/${target}`)
    families.value = res.families
    deleteDialog.value = false
    method.value = methods.value.custom[0]?.name || ''
    await loadConfig()
    app.toast(app.t('train.deleted', undefined, { name: target }))
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    saving.value = false
  }
}

async function quickEnqueue(chain: boolean, time: string | null) {
  if (!ready.value || busy.value || sectionUrl.value) return
  submitting.value = true
  pageError.value = ''
  try {
    const variant = activeVariant.value
    const preset = app.hardwarePreset
    if (dirty.value && !(await saveConfig())) return
    const res = await api.post('/api/anima/train', {
      variant, preset, chain_preprocess: chain, start: null, not_before: time,
    })
    enqueue.value = false
    await showJob(res.job_id, variant)
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    submitting.value = false
  }
}

async function startTrain(chainPreprocess: boolean) {
  if (!ready.value || busy.value) return
  pageError.value = ''
  if (method.value === 'soup' && !soup.value.path_pattern.trim()) {
    pageError.value = app.t('soup.required')
    return
  }
  submitting.value = true
  try {
    if (dirty.value && !(await saveConfig())) return
    if (sectionUrl.value) {
      const url = isTask.value ? sectionUrl.value + '/train' : `/api/toolkits/${method.value}/run`
      const res = await api.post(url, method.value === 'soup' ? soup.value : undefined)
      await showJob(res.job_id, methods.value[group.value].find(m => m.name === method.value)?.label || method.value)
      return
    }
    pendingChain.value = chainPreprocess
    const pf = await api.post(`/api/anima/preflight/${activeVariant.value}`, {
      preset: app.hardwarePreset,
    })
    if (pf.resumable_checkpoint || (!chainPreprocess && pf.needs_preprocess)) {
      preflightData.value = pf
      preflightDialog.value = true
      return
    }
    await executeSubmit(chainPreprocess)
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    submitting.value = false
  }
}

async function showJob(id: string, job: string) {
  app.toast(app.t('queue.queued', undefined, { job, id }))
  await daemon.refresh()
  daemon.watchJobLogs(id)
  app.consoleOpen = true
}

async function executeSubmit(chainPreprocess: boolean, wipeCheckpoint = false) {
  preflightDialog.value = false
  submitting.value = true
  pageError.value = ''
  try {
    if (wipeCheckpoint) {
      await api.post('/api/anima/checkpoint/wipe', {
        variant: activeVariant.value,
        preset: app.hardwarePreset,
      })
    }
    const res = await api.post('/api/anima/train', {
      variant: activeVariant.value,
      preset: app.hardwarePreset,
      chain_preprocess: chainPreprocess,
    })
    const job = chainPreprocess ? `${app.t('nav.prep')} → ${activeVariant.value}` : app.t('nav.train')
    await showJob(res.job_id, job)
  } catch (err: any) {
    pageError.value = err.message
  } finally {
    submitting.value = false
  }
}

watch(() => app.hardwarePreset, () => {
  if (!sectionUrl.value && (props.controlOnly || recipes.value.length)) void loadConfig()
})

onMounted(async () => {
  try {
    await loadVariants()
    await loadConfig()
  } catch (err: any) {
    loading.value = false
    pageError.value = err.message || app.t('train.loadError')
  }
})
</script>

<template>
  <div class="kg-page">
    <TrainingMethods
      :page-key="controlOnly ? 'easycontrol' : experimentalOnly ? 'experimental' : 'train'"
      :path="configPath"
      :adapter="activeVariant"
      :adapters="adapters"
      :adapter-hint="adapterHint"
      :title="app.t(controlOnly ? 'editor.pairTask' : experimentalOnly ? 'nav.experimental' : 'editor.method')"
      :guide="!!method"
      :recipe="method"
      :recipes="recipeOptions"
      :recipe-hint="recipeHint"
      :disabled="busy || loading"
      @adapter="selectAdapter"
      @recipe="selectMethod('lora', $event)"
      @reset="loadConfig"
      @explain="openMethodGuide"
    >
      <template #actions>
        <div
          v-if="!controlOnly && !experimentalOnly && hasCustomVariants"
          class="kg-seg wb-method-family"
          role="group"
          :aria-label="app.t('editor.family')"
        >
          <button
            v-for="key in groups"
            :key="key"
            type="button"
            :disabled="busy || loading"
            :aria-pressed="group === key"
            @click="group !== key && selectMethod(key)"
          >
            {{ app.t('train.group.' + key) }}
          </button>
        </div>
        <button
          v-if="group === 'lora' || group === 'custom'"
          type="button"
          class="kg-btn small"
          :disabled="busy || loading || (!!method && !ready)"
          @click="cloneError = ''; cloneDialog = true"
        >
          <i class="kg-i kg-i-add" />{{ app.t('train.clone') }}
        </button>
        <button
          v-if="isCustom"
          type="button"
          class="kg-btn stop small"
          :disabled="busy || loading"
          @click="deleteDialog = true"
        >
          <i class="kg-i kg-i-trash-can" />{{ app.t('train.delete') }}
        </button>
      </template>
      <template v-if="group !== 'lora'" #selection>
        <MethodPicker
          v-if="methodOptions.length"
          :menu="group === 'control'"
          :options="methodOptions"
          :selected="method"
          :hint="selectionHint"
          :label="app.t(group === 'control' ? 'i2i.task' : 'train.variant')"
          :disabled="busy"
          @choose="selectMethod(group, $event)"
        />
        <p v-if="group === 'custom' && !methodOptions.length" class="kg-caption all">{{ app.t('train.noCustom') }}</p>
      </template>
    </TrainingMethods>

    <InlineError
      :message="pageError"
      :retry-label="!ready ? app.t('common.refresh') : undefined"
      :dismissible="ready"
      @retry="loadConfig"
      @dismiss="pageError = ''"
    />

    <div v-if="loading" class="kg-card kg-bones wb-editor-skeleton">
      <span class="kg-bone" style="--w: 38%; --h: 1.1rem" />
      <span class="kg-bone" style="--w: 92%; --h: 0.85rem" />
      <span class="kg-bone" style="--w: 75%; --h: 0.85rem" />
    </div>
    <template v-else-if="ready">
      <!-- Lint Warnings -->
      <div v-if="lintIssues.length" class="kg-note waits">
        <i class="kg-i kg-i-warning-alt" />
        <div class="words">
          <b>{{ app.t('train.warnings', undefined, { count: lintIssues.length }) }}</b>
          <div v-for="(issue, idx) in lintIssues.slice(0, 4)" :key="idx" class="kg-caption kg-mono">
            {{ issue.message }}
          </div>
        </div>
        <div class="kg-acts">
          <button type="button" class="kg-btn small" @click="cleanUnknownKeys">
            {{ app.t('train.clean') }}
          </button>
        </div>
      </div>

      <ParameterEditor
        :key="method"
        :mode="modeTab"
        :groups="formGroups"
        :busy="busy"
        :lock-form="!!tomlError || (!!sectionUrl && dirty && modeTab === 'source')"
        :lock-source="!!sectionUrl && dirty && modeTab !== 'source'"
        :notice="sectionUrl && dirty ? app.t('train.saveBeforeSwitch') : ''"
        @update:mode="onModeChange"
        @change="editParameter"
      >
        <template #source>
          <SourceEditor
            v-model="rawToml"
            :name="configPath"
            :busy="busy"
            :invalid="tomlError"
            @update:model-value="dirty = true; sourceDirty = true; tomlError = ''"
          >
            <span class="kg-caption">{{ app.t('train.validation') }}</span>
          </SourceEditor>
        </template>
      </ParameterEditor>
    </template>

    <TrainingActions
      v-if="ready"
      :dirty="dirty"
      :saving="saving"
      :disabled="busy"
      :running="submitting"
      :standalone="!!sectionUrl"
      :notice="dirty && recipe ? app.t('train.baseHint', undefined, { name: activeVariant }) : ''"
      :context="sectionUrl ? activeLabel : activeLabel + ' / ' + presetLabel"
      :start-label="app.t(controlOnly ? 'easy.start' : method === 'soup' ? 'soup.run' : method === 'turbo' ? 'train.startTurbo' : 'train.start')"
      @save="saveConfig"
      @enqueue="enqueue = true"
      @start="startTrain"
    />

    <QuickQueueDialog v-if="enqueue" line="anima" :busy="busy" @close="enqueue = false" @submit="quickEnqueue" />

    <ConfirmDialog
      :open="deleteDialog"
      :title="app.t('train.confirmDelete', undefined, { name: activeVariant })"
      :cancel-label="app.t('common.keep')"
      :confirm-label="app.t('train.delete')"
      destructive
      :busy="busy"
      @cancel="deleteDialog = false"
      @confirm="deleteCustomVariant"
    >
      <p><code class="kg-code">{{ configPath }}</code></p>
    </ConfirmDialog>

    <!-- Clone Variant Dialog -->
    <KgDialog :open="cloneDialog" :title="app.t('train.cloneAs')" @close="cloneDialog = false">
      <InlineError :message="cloneError" dismissible @dismiss="cloneError = ''" />
      <div class="kg-field">
        <label>{{ app.t('train.id') }}</label>
        <input v-model="cloneName" :aria-label="app.t('train.id')" class="kg-input mono" placeholder="my_char_lora" />
        <span class="hint">{{ app.t('train.idHint') }}</span>
      </div>
      <div class="kg-field">
        <label>{{ app.t('train.label') }}</label>
        <input v-model="cloneLabel" :aria-label="app.t('train.label')" class="kg-input" :placeholder="app.t('train.example')" />
      </div>
      <template #footer>
        <div class="kg-acts end stack" style="width: 100%">
          <button type="button" class="kg-btn" @click="cloneDialog = false">
            {{ app.t('common.cancel') }}
          </button>
          <button type="button" class="kg-btn main" :disabled="cloning || !cloneName.trim()" @click="createClone">
            {{ app.t('train.create') }}
          </button>
        </div>
      </template>
    </KgDialog>

    <!-- Preflight Confirmation Dialog -->
    <KgDialog
      v-if="preflightData"
      :open="preflightDialog"
      wide="32rem"
      :title="app.t('train.preflight')"
      @close="preflightDialog = false"
    >
      <div v-if="preflightData.resumable_checkpoint" class="kg-note waits">
        <i class="kg-i kg-i-warning-alt" />
        <div class="words">
          <b>{{ app.t('train.checkpoint') }}</b>
          <div class="kg-parts">
            <span>{{ app.t('train.step') }} {{ preflightData.resumable_checkpoint.step }}</span>
            <code class="kg-code">{{ preflightData.resumable_checkpoint.state_dir }}</code>
          </div>
        </div>
      </div>
      <div v-if="preflightData.needs_preprocess" class="kg-note waits">
        <i class="kg-i kg-i-information" />
        <div class="words">
          <b>{{ app.t('train.incomplete') }}</b>
          <div class="kg-parts kg-mono">
            <span>{{ app.t('prep.latents') }}={{ preflightData.cache_counts?.latents || 0 }}</span>
            <span>te={{ preflightData.cache_counts?.te || 0 }}</span>
            <span>pe={{ preflightData.cache_counts?.pe || 0 }}</span>
          </div>
        </div>
      </div>
      <template #footer>
        <div class="kg-acts end stack" style="width: 100%">
          <button type="button" class="kg-btn first" @click="preflightDialog = false">
            {{ app.t('common.cancel') }}
          </button>
          <button
            v-if="preflightData.resumable_checkpoint"
            type="button"
            class="kg-btn final"
            @click="executeSubmit(pendingChain, true)"
          >
            {{ app.t('train.fresh') }}
          </button>
          <button
            v-if="preflightData.needs_preprocess"
            type="button"
            class="kg-btn main"
            @click="executeSubmit(true, false)"
          >
            {{ app.t('train.preprocessFirst') }}
          </button>
          <button
            v-else
            type="button"
            class="kg-btn main"
            @click="executeSubmit(pendingChain, false)"
          >
            {{ app.t('train.resume') }}
          </button>
        </div>
      </template>
    </KgDialog>
  </div>
</template>
