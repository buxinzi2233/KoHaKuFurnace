import { defineStore } from 'pinia'
import { computed, onScopeDispose, ref, watch } from 'vue'
import { api } from '@/api/client'
import { EN_LOCALE, ensureLocale, loadedLocales, type LangCode } from '@/i18n/loader'

export type ThemeMode = 'dark' | 'light' | 'system'
export type ModelMode = 'anima' | 'moss' | 'qwen'
export type { LangCode } from '@/i18n/loader'

export interface GpuInfo {
  index: number
  name: string
  util_pct: number | null
  mem_util_pct: number | null
  vram_used_mb: number | null
  vram_total_mb: number | null
  vram_used_gb: number | null
  vram_total_gb: number | null
  vram_pct: number | null
  temp_c: number | null
  power_draw_w: number | null
  power_limit_w: number | null
  clock_gr_mhz: number | null
  fan_pct: number | null
}

interface DiskInfo {
  path: string
  free_gb: number
  total_gb: number
  used_pct: number
  low_space: boolean
}

export interface Telemetry {
  gpus: GpuInfo[]
  cpu: { pct: number; cores_physical: number | null; cores_logical: number | null; freq_mhz: number | null }
  memory: {
    used_gb: number; total_gb: number; pct: number
    swap_used_gb: number; swap_total_gb: number; swap_pct: number
  }
  disks: { workspace: DiskInfo; models: DiskInfo & { same_mount: boolean } }
  summary: {
    dataset_images: number; anima_latents: number; anima_te: number; anima_pe: number
    moss_cached: number; qwen_cached?: number; qwen_model_ready?: boolean
    installed_assets: number; total_assets: number
  }
}

export interface PresetItem {
  id: string
  label: string
  description: string
  values: Record<string, unknown>
  builtin: boolean
}

type PresetLists = Record<ModelMode, PresetItem[]>
type PresetInput = Pick<PresetItem, 'label' | 'values'> & {
  line: ModelMode
  id?: string
  description?: string
}

export interface ToastItem {
  id: number
  text: string
  tone: 'sage' | 'amber' | 'iolite'
  undo?: () => void
}

export interface HardwarePreset {
  name: string
  label: string
  description: string
  vram: string
  is_gui_preset?: boolean
}

interface FieldText {
  label?: string
  help?: string
}

interface StageFieldText extends FieldText {
  choices?: Record<string, string>
}

export const LANG_HTML_MAP: Record<LangCode, string> = {
  cn: 'zh-CN',
  en: 'en',
  ja: 'ja',
  ko: 'ko',
}

export const useAppStore = defineStore('app', () => {
  const ready = ref(false)
  const theme = ref<ThemeMode>('dark')
  const lang = ref<LangCode>('cn')
  const modelMode = ref<ModelMode>('anima')
  const hardwarePreset = ref<string>('')
  const allPresetDetails = ref<HardwarePreset[]>([])
  const mossHardwarePreset = ref('moss_int8_16gb')
  const qwenHardwarePreset = ref('qwen_auto')
  const presetsByLine = ref<PresetLists>({ anima: [], moss: [], qwen: [] })
  const shellError = ref('')

  function presetLabel(preset: PresetItem) {
    if (!preset.builtin) return preset.label
    return t('preset.label.' + preset.id, t('preset.' + preset.id, preset.label))
  }
  function presetDescription(preset: PresetItem) {
    return preset.builtin ? t('preset.desc.' + preset.id, preset.description) : preset.description
  }
  const activeLinePresets = computed(() => presetsByLine.value[modelMode.value] || [])
  const activeHardwarePresetId = computed(() =>
    modelMode.value === 'moss'
      ? mossHardwarePreset.value
      : modelMode.value === 'qwen'
        ? qwenHardwarePreset.value
        : hardwarePreset.value,
  )
  const activeHardwarePresetObj = computed(() =>
    activeLinePresets.value.find(p => p.id === activeHardwarePresetId.value) ?? null,
  )
  const hardwarePresets = computed<HardwarePreset[]>(() => presetsByLine.value.anima.length
    ? presetsByLine.value.anima.map(p => ({
        vram: '',
        ...allPresetDetails.value.find(d => d.name === p.id),
        name: p.id, label: presetLabel(p), description: presetDescription(p),
      }))
    : allPresetDetails.value.map(p => ({
        ...p,
        label: t('preset.' + p.name, p.label),
        description: t('preset.desc.' + p.name, p.description),
      })))
  const showFieldHints = ref(false)
  const mascotsEnabled = ref(true)
  const mascotOverrides = ref<Record<string, string>>({})
  const debugMode = ref(false)

  const health = ref<{
    root: string
    python: string
    commit: string
    has_torch: boolean
    daemon_running: boolean
  }>({
    root: '',
    python: '',
    commit: '',
    has_torch: false,
    daemon_running: false,
  })

  const telemetry = ref<Telemetry | null>(null)
  const gpus = computed(() => telemetry.value?.gpus ?? [])
  const strings = ref<Record<string, string>>({})
  const mossStrings = ref<Record<string, string>>({})
  const qwenStrings = ref<Record<string, string>>({})
  const stageFields = ref<Record<string, StageFieldText>>({})
  const mossFields = ref<Record<string, FieldText>>({})
  const mossFieldsGenerate = ref<Record<string, FieldText>>({})
  const qwenFields = ref<Record<string, FieldText>>({})
  const qwenFieldsGenerate = ref<Record<string, FieldText>>({})
  const fieldHelpMap = ref<Record<string, string>>({})
  const preprocessFieldHelpMap = ref<Record<string, string>>({})

  const consoleOpen = ref(false)
  const explainDrawer = ref<{
    open: boolean
    title: string
    html: string
    source: 'method' | 'field'
  }>({ open: false, title: '', html: '', source: 'field' })

  const toasts = ref<ToastItem[]>([])
  let toastSeq = 0
  let gpuTimer: ReturnType<typeof setInterval> | null = null
  function syncTelemetry() {
    if (gpuTimer) clearInterval(gpuTimer)
    gpuTimer = null
    if (document.hidden) return
    void refreshGpu()
    gpuTimer = setInterval(refreshGpu, 3000)
  }
  onScopeDispose(() => {
    if (gpuTimer) clearInterval(gpuTimer)
    document.removeEventListener('visibilitychange', syncTelemetry)
  })

  const primaryGpu = computed(() => gpus.value[0] ?? null)

  function applyDomTheme(mode: ThemeMode) {
    if (typeof document === 'undefined') return
    const root = document.documentElement
    root.classList.add('wb-theme-snap')
    if (mode === 'system') {
      delete root.dataset.theme
      root.classList.remove('dark', 'light')
    } else {
      root.dataset.theme = mode
      root.classList.toggle('dark', mode === 'dark')
      root.classList.toggle('light', mode === 'light')
    }
    void root.offsetHeight
    const restoreTransitions = () => root.classList.remove('wb-theme-snap')
    if (typeof requestAnimationFrame === 'function') requestAnimationFrame(restoreTransitions)
    else restoreTransitions()
  }

  function applyDomLang(code: LangCode) {
    document.documentElement.lang = LANG_HTML_MAP[code] || 'zh-CN'
  }

  function toast(
    text: string,
    tone: ToastItem['tone'] = 'sage',
    undo?: () => void,
  ) {
    const id = ++toastSeq
    toasts.value = [{ id, text, tone, undo }]
    setTimeout(() => {
      toasts.value = toasts.value.filter(item => item.id !== id)
    }, undo ? 7000 : 3600)
  }

  function dismissToast(id: number) {
    toasts.value = toasts.value.filter(item => item.id !== id)
  }

  watch(lang, code => {
    void ensureLocale(code)
  })

  function activeDict(code: LangCode = lang.value): Record<string, string> {
    return loadedLocales.value[code] ?? EN_LOCALE
  }

  function t(key: string, fallback?: string, params?: Record<string, string | number>): string {
    const val = activeDict()[key] ?? strings.value[key] ?? EN_LOCALE[key] ?? fallback ?? key
    if (!params) return val
    return val.replace(/\{(\w+)\}/g, (token, name) => String(params[name] ?? token))
  }

  function tm(key: string, fallback?: string): string {
    return mossStrings.value[key] ?? strings.value[key] ?? fallback ?? key
  }

  function tq(key: string, fallback?: string, params?: Record<string, string | number>): string {
    const val = qwenStrings.value[key] ?? fallback ?? key
    if (!params) return val
    return val.replace(/\{(\w+)\}/g, (token, name) => String(params[name] ?? token))
  }

  function stageField(stageId: string, dest: string): StageFieldText {
    return stageFields.value[`${stageId}.${dest}`] || {}
  }

  function mossField(name: string, isGenerate = false): FieldText {
    const generation = isGenerate ? mossFieldsGenerate.value[name] : undefined
    const field = mossFields.value[name]
    const local = activeDict()
    return {
      label: generation?.label || field?.label || local['mossField.' + name],
      help: generation?.help || field?.help || local['mossHelp.' + name],
    }
  }

  function qwenField(name: string, isGenerate = false): FieldText {
    const generation = isGenerate ? qwenFieldsGenerate.value[name] : undefined
    const field = qwenFields.value[name]
    const local = activeDict()
    return {
      label: generation?.label || field?.label || local['qwenField.' + name] || local['mossField.' + name],
      help: generation?.help || field?.help || local['qwenHelp.' + name] || local['mossHelp.' + name],
    }
  }

  function fieldLabel(key: string): string {
    return activeDict()['field.' + key] || ''
  }

  function fieldHelp(key: string, isPreprocess = false): string {
    const local = activeDict()['fieldHelp.' + key]
    if (local) return local
    if (isPreprocess) return preprocessFieldHelpMap.value[key] || fieldHelpMap.value[key] || ''
    return fieldHelpMap.value[key] || ''
  }

  function showExplain(title: string, html: string, source: 'method' | 'field' = 'field') {
    explainDrawer.value = { open: true, title, html, source }
  }

  function closeExplain() {
    explainDrawer.value.open = false
  }

  async function loadI18n(code: LangCode) {
    const res = await api.get(`/api/i18n?lang=${code}`)
    if (code !== lang.value) return
    strings.value = res.strings || {}
    mossStrings.value = res.moss_strings || {}
    qwenStrings.value = res.qwen_strings || {}
    stageFields.value = res.stage_fields || {}
    mossFields.value = res.moss_fields || {}
    mossFieldsGenerate.value = res.moss_fields_generate || {}
    qwenFields.value = res.qwen_fields || {}
    qwenFieldsGenerate.value = res.qwen_fields_generate || {}
    fieldHelpMap.value = res.field_help || {}
    preprocessFieldHelpMap.value = res.preprocess_field_help || {}
  }

  let polling = false
  async function refreshGpu() {
    if (polling) return
    polling = true
    try {
      telemetry.value = await api.get<Telemetry>('/api/system/telemetry')
    } catch {
      // Keep the previous reading during transient failures.
    } finally {
      polling = false
    }
  }

  function updatePresets(payload: Partial<PresetLists>) {
    presetsByLine.value = {
      anima: payload.anima ?? presetsByLine.value.anima,
      moss: payload.moss ?? presetsByLine.value.moss,
      qwen: payload.qwen ?? presetsByLine.value.qwen,
    }
  }

  async function loadPresets() {
    updatePresets(await api.get<PresetLists>('/api/presets'))
  }

  async function bootstrap() {
    applyDomTheme(theme.value)
    applyDomLang(lang.value)
    try {
      const telemetryPromise = refreshGpu()
      const presetsPromise = loadPresets().catch(err => { shellError.value = err.message })
      const [h, s, v] = await Promise.all([
        api.get('/api/health'),
        api.get('/api/settings'),
        api.get('/api/anima/variants'),
      ])
      health.value = {
        root: h.root,
        python: h.python,
        commit: h.commit,
        has_torch: h.has_torch,
        daemon_running: h.daemon_running,
      }
      const cfg = s.settings || {}
      theme.value = (cfg.theme as ThemeMode) || 'dark'
      const nextLang = (cfg.language as LangCode) || 'cn'

      const urlMode = new URLSearchParams(location.search).get('mode')
      modelMode.value =
        urlMode === 'moss' || urlMode === 'anima' || urlMode === 'qwen'
          ? urlMode
          : (cfg.model_mode as ModelMode) || 'anima'

      mascotsEnabled.value = cfg.mascots_enabled !== false
      mascotOverrides.value = cfg.mascot_overrides || {}
      showFieldHints.value = Boolean(cfg.show_field_hints)
      debugMode.value = Boolean(cfg.debug_mode)

      allPresetDetails.value = v.all_preset_details?.length ? v.all_preset_details : v.hardware_presets || []
      hardwarePreset.value = cfg.hardware_preset || v.active_preset || ''

      applyDomTheme(theme.value)
      mossHardwarePreset.value = cfg.moss_hardware_preset || 'moss_int8_16gb'
      qwenHardwarePreset.value = cfg.qwen_hardware_preset || 'qwen_auto'
      await ensureLocale(nextLang)
      lang.value = nextLang
      applyDomLang(nextLang)
      await Promise.all([
        loadI18n(nextLang),
        telemetryPromise,
        presetsPromise,
      ])
    } finally {
      ready.value = true
    }

    document.addEventListener('visibilitychange', syncTelemetry)
    if (!gpuTimer && !document.hidden) gpuTimer = setInterval(refreshGpu, 3000)
  }

  async function setTheme(next: ThemeMode) {
    theme.value = next
    applyDomTheme(next)
    try {
      await api.patch('/api/settings', { theme: next })
    } catch {
      // non-fatal
    }
  }

  async function toggleTheme() {
    const cur =
      theme.value === 'system'
        ? matchMedia('(prefers-color-scheme: dark)').matches
          ? 'dark'
          : 'light'
        : theme.value
    await setTheme(cur === 'dark' ? 'light' : 'dark')
  }

  async function setLanguage(next: LangCode) {
    await ensureLocale(next)
    lang.value = next
    applyDomLang(next)
    await Promise.all([
      api.patch('/api/settings', { language: next }),
      loadI18n(next),
    ])
  }

  async function setModelMode(next: ModelMode) {
    modelMode.value = next
    try {
      await api.patch('/api/settings', { model_mode: next })
    } catch {
      // non-fatal
    }
  }

  async function selectPreset(line: ModelMode, id: string) {
    const key =
      line === 'moss'
        ? 'moss_hardware_preset'
        : line === 'qwen'
          ? 'qwen_hardware_preset'
          : 'hardware_preset'
    await api.patch('/api/settings', { [key]: id })
    if (line === 'moss') mossHardwarePreset.value = id
    else if (line === 'qwen') qwenHardwarePreset.value = id
    else hardwarePreset.value = id
  }

  function setHardwarePreset(next: string) {
    return selectPreset('anima', next).catch(err => { shellError.value = err.message })
  }

  function setActiveHardwarePreset(id: string) {
    return selectPreset(modelMode.value, id)
  }

  async function saveCustomPreset(input: PresetInput) {
    const result = await api.post<PresetLists & { preset: PresetItem }>('/api/presets', input)
    updatePresets(result)
    return result.preset
  }

  async function deleteCustomPreset(line: ModelMode, id: string) {
    const result = await api.del<PresetLists>('/api/presets/' + line + '/' + encodeURIComponent(id))
    updatePresets(result)
    const activeId =
      line === 'moss'
        ? mossHardwarePreset.value
        : line === 'qwen'
          ? qwenHardwarePreset.value
          : hardwarePreset.value
    if (id === activeId) {
      const fallback = line === 'moss' ? 'moss_int8_16gb' : line === 'qwen' ? 'qwen_auto' : 'default'
      const list = result[line] || []
      await selectPreset(line, list.find(p => p.id === fallback)?.id ?? list[0]?.id ?? fallback)
    }
  }

  async function setMascotsEnabled(val: boolean) {
    mascotsEnabled.value = val
    await api.patch('/api/settings', { mascots_enabled: val })
  }

  async function setShowFieldHints(val: boolean) {
    showFieldHints.value = val
    try {
      await api.patch('/api/settings', { show_field_hints: val })
    } catch {
      // non-fatal
    }
  }

  async function setMascotOverride(pageKey: string, girl: string) {
    const next = { ...mascotOverrides.value }
    if (!girl) delete next[pageKey]
    else next[pageKey] = girl
    mascotOverrides.value = next
    await api.patch('/api/settings', { mascot_overrides: next })
  }

  async function setDebugMode(val: boolean) {
    debugMode.value = val
    await api.patch('/api/settings', { debug_mode: val })
  }

  return {
    ready,
    theme,
    lang,
    modelMode,
    hardwarePreset,
    hardwarePresets,
    mossHardwarePreset,
    qwenHardwarePreset,
    presetsByLine,
    presetLabel,
    presetDescription,
    activeLinePresets,
    activeHardwarePresetId,
    activeHardwarePresetObj,
    setActiveHardwarePreset,
    selectPreset,
    loadPresets,
    saveCustomPreset,
    deleteCustomPreset,
    telemetry,
    allPresetDetails,
    stageFields,
    mossFields,
    mossFieldsGenerate,
    qwenFields,
    qwenFieldsGenerate,
    stageField,
    mossField,
    qwenField,
    fieldLabel,
    showFieldHints,
    mascotsEnabled,
    mascotOverrides,
    debugMode,
    health,
    gpus,
    primaryGpu,
    strings,
    mossStrings,
    qwenStrings,
    shellError,
    consoleOpen,
    explainDrawer,
    toasts,
    t,
    tm,
    tq,
    mossUi: tm,
    fieldHelp,
    toast,
    dismissToast,
    showExplain,
    closeExplain,
    bootstrap,
    refreshGpu,
    setTheme,
    toggleTheme,
    setLanguage,
    setModelMode,
    setHardwarePreset,
    setMascotsEnabled,
    setShowFieldHints,
    setMascotOverride,
    setDebugMode,
  }
})
