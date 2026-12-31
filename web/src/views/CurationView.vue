<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import FormActions from '@/components/FormActions.vue'
import InlineError from '@/components/InlineError.vue'
import KgDialog from '@/components/KgDialog.vue'
import KgSelect, { type SelectOption } from '@/components/KgSelect.vue'
import ParameterEditor from '@/components/ParameterEditor.vue'
import PathInput from '@/components/PathInput.vue'
import SearchInput from '@/components/SearchInput.vue'
import { resolutionLevels, type EditorMode, type Parameter, type ParameterGroup } from '@/utils/parameters'
import { requestLeaveConfirmation, useUnsavedGuard } from '@/utils/useUnsavedGuard'

const metrics = ['total', 'captioned', 'excluded', 'masked'] as const
const filters = ['all', 'captioned', 'uncaptioned', 'excluded', 'masked'] as const
type Filter = typeof filters[number]
type FieldValue = string | number | boolean | (string | number)[] | null
interface Field {
  dest: string
  kind: string
  default: FieldValue
  label: string
  help: string
  choices: string[] | null
  shown: boolean
  advanced: boolean
  gate: string | null
  path: boolean
  path_kind: 'dir' | 'file'
}
interface Stage {
  id: string
  available: boolean
  error?: string
  apply?: boolean
  fields: Field[]
}
interface Workspace {
  roots: { src: string }
  summary: Record<typeof metrics[number], number>
  truncated: boolean
  export_stale: boolean
  stages: Stage[]
}
interface Row {
  rel: string
  name: string
  w: number | null
  h: number | null
  has_caption: boolean
  caption_preview: string
  excluded: boolean
  has_mask: boolean
}
interface Page {
  total: number
  filtered: number
  offset: number
  limit: number
  truncated: boolean
  items: Row[]
}
interface Parsed {
  flat_tags: string[]
  spans: { start: number; end: number; kind: string; clause: number }[]
  clauses: { header: string; tags: string[]; position: string }[]
}
interface Version {
  kind: string
  rung: string
  note: string
  editable: boolean
  exists: boolean
  text: string
  parsed: Parsed | null
}
interface Item {
  rel: string
  detail: {
    image: { width: number | null; height: number | null } | null
    excluded: object | null
    versions: Version[]
  }
  parsed: Parsed
  ocr: { seq: number; text: string; usable: boolean }[]
  has_mask: boolean
}

const app = useAppStore()
const daemon = useDaemonStore()
const mode = ref<'gallery' | 'stages'>('gallery')
const state = ref<Workspace>()
const source = ref('')
const busy = ref('')
const error = ref('')
const panelUrl = ref('')
const search = ref('')
const query = ref('')
const filter = ref<Filter>('all')
const page = ref<Page>()
const item = ref<Item>()
const overlay = ref(false)
const kind = ref('')
const caption = ref('')
const newTag = ref('')
const tags = ref<string[]>([])
const chipText = ref('')
const stageId = ref('resize')
const forms = ref<Record<string, Record<string, FieldValue>>>({})
const stageMode = ref<EditorMode>('basic')
const stageQuery = ref('')
const pendingJobs = ref(new Set<string>())

const pendingSource = computed(() => source.value.trim() !== state.value?.roots.src)
const grid = ref<HTMLElement>()
const inspector = ref<HTMLElement>()
const zoom = ref(false)
const versions = computed(() => item.value?.detail.versions.filter(v => v.exists || v.editable) ?? [])
const version = computed(() => versions.value.find(v => v.kind === kind.value))
const dirty = computed(() => caption.value !== (version.value?.text ?? ''))
const manualEdit = computed(() => caption.value !== chipText.value)
const locked = computed(() => !!busy.value || !version.value?.editable)
const canRun = computed(() => !busy.value && !pendingSource.value && !dirty.value)
const stage = computed(() => state.value?.stages.find(s => s.id === stageId.value))

useUnsavedGuard(dirty)

const filterCounts = computed<Record<Filter, number>>(() => {
  const s = state.value?.summary
  if (!s) return { all: 0, captioned: 0, uncaptioned: 0, excluded: 0, masked: 0 }
  return {
    all: s.total,
    captioned: s.captioned,
    uncaptioned: Math.max(0, s.total - s.captioned),
    excluded: s.excluded,
    masked: s.masked,
  }
})

const versionOptions = computed<SelectOption[]>(() =>
  versions.value.map(v => {
    const rungLabel = app.t('curation.rung.' + v.rung, v.kind)
    return {
      value: v.kind,
      label: v.rung !== v.kind ? `${rungLabel} (${v.kind})` : rungLabel,
      badge: !v.editable
        ? app.t('curation.readOnly').replace(/[()（）]/g, '').trim()
        : !v.exists
          ? app.t('curation.new').replace(/[()（）]/g, '').trim()
          : undefined,
    }
  }),
)

function choiceLabels(id: string, field: Field) {
  const labels = app.stageField(id, field.dest).choices
  return Object.fromEntries((field.choices ?? []).map(key =>
    [key, labels?.[key] || app.t('curation.choice.' + key, key)],
  ))
}

function asNumArray(value: FieldValue): number[] {
  if (Array.isArray(value)) return value.map(Number).filter(n => Number.isFinite(n) && n > 0)
  const n = Number(value)
  return Number.isFinite(n) && n > 0 ? [n] : [1024]
}

const fields = computed(() => (stage.value?.fields ?? []).filter(f =>
  f.shown && (!f.gate || f.gate === f.dest || forms.value[stageId.value]?.[f.gate]),
))

const stageGroups = computed<ParameterGroup[]>(() => {
  const current = stage.value
  if (!current || !fields.value.length) return []
  const values = forms.value[current.id] ?? {}
  const params: Parameter[] = fields.value.map(field => ({
    key: field.dest,
    value: values[field.dest],
    advanced: field.advanced,
    fieldType: field.kind,
    nullable: field.default == null,
    choices: field.choices,
    choiceLabels: field.choices ? choiceLabels(current.id, field) : undefined,
    levels: field.dest === 'target_res' ? resolutionLevels(asNumArray(values[field.dest])) : undefined,
    browseMode: field.path ? field.path_kind : false,
    label: app.stageField(current.id, field.dest).label
      || app.fieldLabel(field.dest)
      || app.t('curation.field.' + field.dest, field.label),
    help: app.stageField(current.id, field.dest).help
      || app.fieldHelp(field.dest, true)
      || app.t('curation.help.' + field.dest, field.help),
    isPreprocess: true,
  }))
  return [{
    name: current.id,
    title: app.t('curation.stage.' + current.id),
    fields: params,
  }]
})

function onStageChange(_group: string, field: Parameter, value: FieldValue) {
  if (!stage.value) return
  if (!forms.value[stage.value.id]) forms.value[stage.value.id] = {}
  forms.value[stage.value.id][field.key] = value
}

async function perform(action: string, task: () => Promise<void>) {
  if (busy.value) return
  busy.value = action
  error.value = ''
  try {
    await task()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = ''
  }
}

async function mayLeave() {
  if (!dirty.value) return true
  return await requestLeaveConfirmation()
}

function thumb(rel: string, size: 224 | 512, mask = false) {
  return '/api/curation/thumb?rel=' + encodeURIComponent(rel) + (mask ? '&kind=mask' : '&size=' + size)
}

function editVersion(next: Version | undefined) {
  kind.value = next?.kind ?? ''
  caption.value = chipText.value = next?.text ?? ''
  tags.value = [...(next?.parsed?.flat_tags ?? [])]
  newTag.value = ''
}

async function switchVersion(nextKind: string) {
  if (nextKind === kind.value) return
  const next = versions.value.find(v => v.kind === nextKind)
  if (await mayLeave()) editVersion(next)
}

function showItem(next?: Item, preferred?: string) {
  overlay.value = !!next?.has_mask && next.rel === item.value?.rel && overlay.value
  zoom.value = false
  item.value = next
  editVersion(versions.value.find(v => v.kind === preferred)
    ?? versions.value.find(v => v.editable && v.exists)
    ?? versions.value.find(v => v.editable) ?? versions.value[0])
}

async function selectItem(rel: string) {
  if (item.value?.rel === rel || !(await mayLeave())) return
  await perform('item', async () => {
    showItem(await api.get<Item>('/api/curation/item?rel=' + encodeURIComponent(rel)))
    if (window.matchMedia?.('(max-width: 1079px)').matches) {
      await nextTick()
      inspector.value?.scrollIntoView({ block: 'start' })
    }
  })
}

async function loadPage(offset: number, status = filter.value, q = query.value): Promise<void> {
  const params = new URLSearchParams({ offset: String(offset), limit: '60', filter: status, q })
  const next = await api.get<Page>('/api/curation/items?' + params)
  // Saving or restoring the last matching image can remove the entire last page.
  if (offset && offset >= next.filtered) {
    return loadPage(Math.floor(Math.max(0, next.filtered - 1) / next.limit) * next.limit, status, q)
  }
  page.value = next
  query.value = q
  filter.value = status
}

async function browse(offset: number, status = filter.value, q = query.value) {
  if (!(await mayLeave())) return
  await perform('page', async () => {
    await loadPage(offset, status, q)
    showItem()
    if (grid.value) grid.value.scrollTop = 0
  })
}

async function refresh(applySource = false) {
  const next = applySource
    ? await api.post<Workspace>('/api/curation/roots', { src: source.value.trim() })
    : await api.get<Workspace>('/api/curation/state')
  const reset = applySource || next.roots.src !== state.value?.roots.src
  if (reset) {
    source.value = next.roots.src
    search.value = query.value = ''
    filter.value = 'all'
    page.value = undefined
    showItem()
    forms.value = Object.fromEntries(next.stages.map(s => [
      s.id, Object.fromEntries(s.fields.filter(f => f.shown).map(f => [
        f.dest,
        // Match PreprocessView default so the 1024 tier is visibly highlighted out of the box.
        f.dest === 'target_res' && f.default == null ? [1024] : f.default,
      ])),
    ]))
  }
  state.value = next
  await loadPage(page.value?.offset ?? 0)
}

async function rescan() {
  if (await mayLeave()) await perform('roots', () => refresh(true))
}

function openPanel() {
  return perform('panel', async () => {
    const res = await api.post<{ url: string | null; warnings: string[] }>('/api/anime-tools/start', {
      source_image_dir: state.value?.roots.src,
    })
    panelUrl.value = res.url ?? ''
    if (res.url) window.open(res.url, '_blank', 'noopener')
    else app.toast(app.t('curation.launched'), 'amber')
    if (res.warnings?.length) app.toast(res.warnings.join('; '), 'amber')
  })
}

// Python spans count Unicode code points. Keep the original clause suffix intact,
// including OCR punctuation and quoted commas. Free typing invalidates those spans.
function updateTags(next: string[]) {
  const current = version.value
  if (!current?.editable || manualEdit.value) return
  const chars = Array.from(current.text)
  const parsed = current.parsed
  const header = parsed?.spans.find(s => s.kind === 'header')
  const last = parsed?.spans.filter(s => s.clause < 0).at(-1)
  let suffix = ''
  if (header) {
    suffix = next.length && last ? chars.slice(last.end).join('')
      : (next.length ? '. ' : '') + chars.slice(header.start).join('')
  } else if (last && next.length) {
    suffix = chars.slice(last.end).join('')
  }
  tags.value = next
  caption.value = chipText.value = next.join(', ') + suffix
}

function addTag() {
  const tag = newTag.value.trim()
  if (!tag || locked.value || manualEdit.value) return
  if (/[,"\r\n]|\.\s/.test(tag)) {
    app.toast(app.t('curation.singleTag'), 'amber')
    return
  }
  if (!tags.value.includes(tag)) updateTags([...tags.value, tag])
  newTag.value = ''
}

function saveCaption() {
  const selected = item.value
  if (!selected || locked.value || !dirty.value || !caption.value.trim()) return
  return perform('save', async () => {
    const res = await api.post<{ detail: { versions: Version[]; variants_stale: boolean } }>(
      '/api/curation/caption', { rel: selected.rel, kind: kind.value, text: caption.value },
    )
    selected.detail.versions = res.detail.versions
    editVersion(versions.value.find(v => v.kind === kind.value))
    app.toast(app.t(res.detail.variants_stale ? 'curation.variantsStale' : 'curation.saved'),
      res.detail.variants_stale ? 'amber' : 'sage')
    await refresh()
  })
}

async function applyExclude(rel: string, excluded: boolean) {
  await api.post('/api/curation/exclude', { rel, excluded })
  await refreshSelection()
}

function toggleExcluded() {
  const selected = item.value
  if (!selected || dirty.value) return
  const rel = selected.rel
  const prevExcluded = Boolean(selected.detail.excluded)
  const nextExcluded = !prevExcluded
  return perform('exclude', async () => {
    await applyExclude(rel, nextExcluded)
    app.toast(
      app.t(nextExcluded ? 'curation.excludedToast' : 'curation.restoredToast', undefined, { name: rel }),
      'sage',
      () => { void perform('exclude', () => applyExclude(rel, prevExcluded)) },
    )
  })
}

async function refreshSelection() {
  const rel = item.value?.rel
  await refresh()
  if (rel && item.value) {
    showItem(await api.get<Item>('/api/curation/item?rel=' + encodeURIComponent(rel)), kind.value)
  }
}

function runStage(apply: boolean, quickExport = false) {
  if (!canRun.value || (!quickExport && !stage.value?.available)) return
  return perform(quickExport ? 'export' : apply ? 'run' : 'preview', async () => {
    const body = quickExport ? { stage_id: 'export', apply: true } : {
      stage_id: stageId.value, apply,
      values: Object.fromEntries(fields.value.map(f => [f.dest, forms.value[stageId.value][f.dest]])),
    }
    const res = await api.post<{ job_id: string }>('/api/curation/stage/run', body)
    pendingJobs.value.add(res.job_id)
    daemon.watchJobLogs(res.job_id)
    app.consoleOpen = true
  })
}

watch(stageId, () => {
  stageMode.value = 'basic'
  stageQuery.value = ''
})

watch(() => [daemon.jobs, busy.value, dirty.value], () => {
  if (busy.value || dirty.value) return
  const finished = daemon.jobs.filter(job => pendingJobs.value.has(job.id)
    && ['done', 'ok', 'failed', 'error', 'errored', 'stopped', 'cancelled'].includes(job.state))
  if (!finished.length) return
  finished.forEach(job => pendingJobs.value.delete(job.id))
  perform('refresh', refreshSelection)
}, { immediate: true })

onMounted(() => {
  perform('refresh', () => refresh())
})
</script>

<template>
  <div class="kg-page wb-curation">
    <DragonGirlCompanion page-key="curation" :size="88">
      <section class="kg-card flush">
      <div class="wb-curation-top kg-stack">
        <div class="kg-row wrap apart">
          <form class="kg-row wrap wb-curation-form kg-grow" @submit.prevent="rescan">
            <label for="curation-source" class="kg-muted">{{ app.t('curation.source') }}</label>
            <div class="wb-curation-source">
              <PathInput id="curation-source" v-model="source" mode="dir" :disabled="!!busy" />
            </div>
            <button type="submit" class="kg-btn" :disabled="!!busy || !source.trim()" :aria-busy="busy === 'roots'">
              <i class="kg-i kg-i-renew" />{{ app.t('curation.rescan') }}
            </button>
          </form>
          <div v-if="state" class="kg-parts wb-curation-facts">
            <span v-for="key in metrics" :key="key">
              {{ app.t('curation.' + key) }} <strong class="kg-mono kg-num">{{ state.summary[key] }}</strong>
            </span>
          </div>
        </div>
        <div v-if="state?.export_stale" class="kg-note waits">
          <i class="kg-i kg-i-warning-alt" />
          <span class="words">{{ app.t('curation.stale') }}</span>
          <div class="kg-acts">
            <button type="button" class="kg-btn small" :disabled="!canRun" @click="runStage(true, true)">
              {{ app.t('curation.exportNow') }}
            </button>
          </div>
        </div>
        <p v-if="dirty" class="kg-caption">{{ app.t('curation.finishEdit') }}</p>
        <p v-else-if="state && pendingSource" class="kg-caption">{{ app.t('curation.pending', undefined, { src: state.roots.src }) }}</p>
        <p v-if="state?.truncated || page?.truncated" class="kg-caption">{{ app.t('curation.truncated') }}</p>
      </div>

      <div class="kg-head fused wb-curation-head">
        <div class="kg-tabs on-card" role="tablist" :aria-label="app.t('curation.title')">
          <button type="button" class="kg-tab" role="tab" :aria-selected="mode === 'gallery'" @click="mode = 'gallery'">
            <i class="kg-i kg-i-image" />{{ app.t('curation.gallery') }}
          </button>
          <button type="button" class="kg-tab" role="tab" :aria-selected="mode === 'stages'" @click="mode = 'stages'">
            <i class="kg-i kg-i-flow-stream" />{{ app.t('curation.stages') }}
          </button>
        </div>
        <div class="kg-acts kg-end wb-curation-head-acts">
          <button type="button" class="kg-btn quiet small" :disabled="!!busy || pendingSource" :aria-busy="busy === 'panel'" @click="openPanel">
            <i class="kg-i kg-i-launch" />{{ app.t('curation.external') }}
          </button>
          <a v-if="panelUrl" class="kg-link" :href="panelUrl" target="_blank" rel="noopener">{{ app.t('common.newTab') }}</a>
          <button type="button" class="kg-btn small" :disabled="!canRun" :aria-busy="busy === 'export'" @click="runStage(true, true)">
            <i class="kg-i kg-i-upload" />{{ app.t('curation.export') }}
          </button>
        </div>
      </div>
      </section>
    </DragonGirlCompanion>

    <InlineError
      :message="error"
      :retry-label="!state || !page ? app.t('common.refresh') : undefined"
      dismissible
      @retry="perform('refresh', () => refresh())"
      @dismiss="error = ''"
    />

    <div v-if="!state && busy" class="kg-card kg-bones" role="status">
      <span class="kg-bone" style="--w: 36%; --h: 1rem" />
      <span class="kg-bone" style="--w: 88%; --h: 0.85rem" />
    </div>

    <div v-if="state && mode === 'gallery'" class="wb-curation-studio">
      <section class="kg-card kg-stack" :aria-busy="busy === 'page'">
        <div class="kg-row wrap">
          <h3>{{ app.t('curation.images') }}</h3>
          <div class="kg-grow wb-curation-search">
            <SearchInput
              v-model="search"
              :placeholder="app.t('curation.search')"
              :aria-label="app.t('curation.search')"
              :disabled="!!busy"
              @enter="browse(0, filter, search.trim())"
              @clear="browse(0, filter, '')"
            />
          </div>
        </div>
        <div class="kg-seg wide" role="group" :aria-label="app.t('curation.images')">
          <button
            v-for="status in filters"
            :key="status"
            type="button"
            :aria-pressed="filter === status"
            :disabled="!!busy"
            @click="browse(0, status, search.trim())"
          >
            {{ app.t(status === 'all' ? 'common.all' : 'curation.' + status) }}
            <span class="kg-num">{{ filterCounts[status] }}</span>
          </button>
        </div>
        <template v-if="page">
          <div v-if="page.filtered" class="kg-pager">
            <span class="where" aria-live="polite">
              {{ app.t('curation.range', undefined, {
                start: page.filtered ? page.offset + 1 : 0, end: page.offset + page.items.length, total: page.filtered,
              }) }}
            </span>
            <button type="button" class="kg-btn icon quiet small" :aria-label="app.t('curation.previous')" :disabled="!!busy || !page.offset"
              @click="browse(page.offset - page.limit)"><i class="kg-i kg-i-chevron-left" /></button>
            <button type="button" class="kg-btn icon quiet small" :aria-label="app.t('curation.next')"
              :disabled="!!busy || page.offset + page.limit >= page.filtered"
              @click="browse(page.offset + page.limit)"><i class="kg-i kg-i-chevron-right" /></button>
          </div>
          <div v-if="page.items.length" ref="grid" class="wb-curation-grid">
            <button v-for="row in page.items" :key="row.rel" type="button" class="wb-curation-thumb"
              :class="{ excluded: row.excluded }" :aria-pressed="item?.rel === row.rel"
              :title="[row.rel, row.caption_preview].filter(Boolean).join('\n')" :disabled="!!busy" @click="selectItem(row.rel)">
              <img :src="thumb(row.rel, 224)" loading="lazy" decoding="async" alt="" />
              <span class="kg-clip kg-mono">{{ row.name }}</span>
              <span class="kg-row kg-caption">
                <span class="kg-dot" :class="row.has_caption ? 'done' : 'away'" role="img"
                  :aria-label="app.t(row.has_caption ? 'curation.captioned' : 'curation.uncaptioned')" />
                <span v-if="row.w && row.h" class="kg-mono">{{ row.w }}×{{ row.h }}</span>
                <i v-if="row.has_mask" class="kg-i kg-i-image kg-end" role="img" :aria-label="app.t('curation.masked')" />
                <i v-if="row.excluded" class="kg-i kg-i-view-off" role="img" :aria-label="app.t('curation.excluded')" />
              </span>
            </button>
          </div>
          <div v-else class="kg-empty">
            <i class="kg-i kg-i-folder" />
            <b>{{ app.t(state.summary.total === 0 ? 'curation.noImages' : 'curation.noMatch') }}</b>
            <p v-if="!state.summary.total">{{ app.t('curation.empty') }}</p>
            <button v-if="query || filter !== 'all'" type="button" class="kg-btn small" :disabled="!!busy"
              @click="search = ''; browse(0, 'all', '')">{{ app.t('curation.clear') }}</button>
          </div>
        </template>
      </section>

      <section v-if="item || page?.items.length || busy === 'item'" ref="inspector" class="kg-card kg-stack wb-curation-inspector" :aria-busy="busy === 'item'">
        <div v-if="!item" class="kg-empty small">
          <i class="kg-i kg-i-edit" />
          <b>{{ app.t('curation.inspector') }}</b>
          <p>{{ app.t(busy === 'item' ? 'curation.loading' : 'curation.select') }}</p>
        </div>
        <template v-else>
          <div class="kg-row">
            <div class="kg-grow">
              <div class="kg-clip kg-mono" :title="item.rel">{{ item.rel }}</div>
              <span v-if="item.detail.image?.width && item.detail.image.height" class="kg-caption kg-mono">
                {{ item.detail.image.width }} × {{ item.detail.image.height }}
              </span>
            </div>
            <button type="button" class="kg-btn small" :class="{ stop: !item.detail.excluded }" :disabled="!!busy || dirty" @click="toggleExcluded">
              <i class="kg-i" :class="item.detail.excluded ? 'kg-i-undo' : 'kg-i-view-off'" />
              {{ app.t(item.detail.excluded ? 'curation.restore' : 'curation.exclude') }}
            </button>
          </div>
          <button type="button" class="wb-curation-preview" :aria-label="app.t('curation.zoom')" @click="zoom = true">
            <img :src="thumb(item.rel, 512)" :alt="item.rel" decoding="async" />
            <img v-if="overlay" class="wb-curation-mask" :src="thumb(item.rel, 512, true)" alt="" decoding="async" />
            <span><i class="kg-i kg-i-zoom-in" /></span>
          </button>
          <label v-if="item.has_mask" class="kg-check">
            <input v-model="overlay" type="checkbox" role="switch" />{{ app.t('curation.overlay') }}
          </label>
          <KgDialog v-if="zoom" :open="zoom" :title="item.rel" wide="60rem" @close="zoom = false">
            <div class="wb-curation-preview enlarged">
              <img :src="thumb(item.rel, 512)" :alt="item.rel" decoding="async" />
              <img v-if="overlay" class="wb-curation-mask" :src="thumb(item.rel, 512, true)" alt="" decoding="async" />
            </div>
          </KgDialog>
          <template v-if="version">
            <div class="kg-row wrap">
              <label for="curation-version" class="kg-muted">{{ app.t('curation.version') }}</label>
              <KgSelect
                id="curation-version"
                class="kg-grow"
                :model-value="kind"
                :options="versionOptions"
                :aria-label="app.t('curation.version')"
                :disabled="!!busy"
                @update:model-value="switchVersion"
              />
            </div>
            <p v-if="version.note" class="kg-caption">{{ version.note }}</p>
            <div class="kg-field">
              <div class="name">
                <label for="curation-caption">{{ app.t('curation.caption') }}</label>
                <span v-if="dirty" class="kg-state kg-end"><span class="kg-dot idle" />{{ app.t('curation.dirty') }}</span>
              </div>
              <textarea id="curation-caption" v-model="caption" class="kg-input mono" rows="5" :readonly="locked" />
            </div>
            <div v-if="version.editable" class="kg-acts end">
              <button type="button" class="kg-btn quiet small" :disabled="locked || !dirty" @click="editVersion(version)">
                <i class="kg-i kg-i-undo" />{{ app.t('curation.revert') }}
              </button>
              <button type="button" class="kg-btn main small" :disabled="locked || !dirty || !caption.trim()" :aria-busy="busy === 'save'" @click="saveCaption">
                <i class="kg-i kg-i-save" />{{ app.t('curation.save') }}
              </button>
            </div>
            <div class="kg-row wrap">
              <strong>{{ app.t('curation.tags') }}</strong>
              <form v-if="version.editable" class="kg-row kg-grow" @submit.prevent="addTag">
                <input v-model="newTag" class="kg-input kg-grow" :disabled="locked || manualEdit"
                  :aria-label="app.t('curation.addTag')" :placeholder="app.t('curation.addTag')" />
                <button type="submit" class="kg-btn icon small" :disabled="locked || manualEdit || !newTag.trim()" :aria-label="app.t('curation.addTag')">
                  <i class="kg-i kg-i-add" />
                </button>
              </form>
            </div>
            <p v-if="manualEdit" class="kg-caption">{{ app.t('curation.parseHint') }}</p>
            <div v-else-if="tags.length" class="wb-curation-tags">
              <span v-for="(tag, i) in tags" :key="i" class="wb-tag-chip">
                {{ tag }}
                <button v-if="version.editable" type="button" :disabled="locked" :aria-label="app.t('curation.removeTag', undefined, { tag })"
                  @click="updateTags(tags.filter((_, index) => index !== i))"><i class="kg-i kg-i-close" /></button>
              </span>
            </div>
            <div v-if="!manualEdit && version.parsed?.clauses.length" class="kg-stack close">
              <strong>{{ app.t('curation.clauses') }}</strong>
              <p v-for="(clause, index) in version.parsed.clauses" :key="index">
                <span class="kg-muted">{{ clause.header }}</span> {{ clause.tags.join(', ') }}
              </p>
            </div>
          </template>
          <div v-if="item.ocr.length" class="kg-stack close">
            <strong>{{ app.t('curation.ocr') }}</strong>
            <p v-for="line in item.ocr" :key="line.seq" :class="{ 'kg-muted': !line.usable }">{{ line.text }}</p>
          </div>
        </template>
      </section>
    </div>

    <div v-else-if="state && mode === 'stages'" class="wb-curation-stages">
      <nav class="kg-card flush kg-list" :aria-label="app.t('curation.stages')">
        <button v-for="(entry, i) in state.stages" :key="entry.id" type="button" class="kg-item"
          :aria-current="stageId === entry.id ? 'step' : undefined" @click="stageId = entry.id">
          <span class="kg-caption kg-mono kg-num">{{ String(i + 1).padStart(2, '0') }}</span>
          <span class="body title">{{ app.t('curation.stage.' + entry.id) }}</span>
          <i v-if="!entry.available" class="kg-i kg-i-warning-alt kg-amber" />
          <i v-else-if="stageId === entry.id" class="kg-i kg-i-chevron-right" />
        </button>
      </nav>
      <div v-if="stage" :key="stage.id" class="kg-stack">
        <InlineError
          v-if="!stage.available"
          :title="app.t('curation.stage.' + stage.id)"
          :message="stage.error || app.t('curation.unavailable')"
        />
        <section v-else-if="!fields.length" class="kg-card kg-stack">
          <div class="kg-row apart">
            <h3>{{ app.t('curation.stage.' + stage.id) }}</h3>
            <span class="kg-caption kg-mono">{{ stage.id }}</span>
          </div>
          <p class="kg-muted">{{ app.t('curation.noFields') }}</p>
        </section>
        <ParameterEditor
          v-else
          v-model:mode="stageMode"
          v-model:query="stageQuery"
          :groups="stageGroups"
          :busy="!!busy"
          lock-source
          @change="onStageChange"
        />
      </div>
    </div>

    <FormActions
      v-if="state && mode === 'stages' && stage?.available"
      hide-save
      :disabled="!canRun"
      :context="app.t('curation.stage.' + stage.id)"
    >
      <template v-if="stage.apply" #secondary>
        <button type="button" class="kg-btn" :disabled="!canRun" :aria-busy="busy === 'preview'" @click="runStage(false)">
          <i class="kg-i kg-i-view" />{{ app.t('curation.preview') }}
        </button>
      </template>
      <button type="button" class="kg-btn main" :disabled="!canRun" :aria-busy="busy === 'run'" @click="runStage(true)">
        <i class="kg-i kg-i-play" />{{ app.t('curation.run') }}
      </button>
    </FormActions>
  </div>
</template>

<style>
/* Native dataset curation */
.wb-curation { overflow-wrap: anywhere; }
.wb-curation-top { padding: var(--kg-space-4) var(--kg-space-5); }
.wb-curation-head {
  padding-inline: var(--kg-space-4);
  align-items: center;
  border-top: 1px solid var(--kg-line);
}
.wb-curation-head-acts { padding-block: var(--kg-space-2); }
.wb-curation-form { min-width: min(100%, 20rem); }
.wb-curation-source { flex: 1 1 16rem; min-width: 0; }
.wb-curation-search { max-width: 24rem; margin-inline-start: auto; }
.wb-curation-studio:has(> :only-child) { grid-template-columns: minmax(0, 1fr); }
.wb-curation-studio > :only-child .kg-seg { justify-self: start; width: auto; }
.wb-curation .kg-seg > button { padding-inline: var(--kg-space-2); }
.wb-curation-facts { color: var(--kg-muted); }
.wb-curation-facts strong { margin-inline-start: var(--kg-space-1); color: var(--kg-text); }
.wb-curation-studio, .wb-curation-stages {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(22rem, 1fr);
  align-items: start;
  gap: var(--kg-space-4);
}
.wb-curation-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 8rem), 1fr));
  gap: var(--kg-space-2);
  padding: var(--kg-space-1);
  max-height: clamp(22rem, 68vh, 54rem);
  overflow-y: auto;
}
.wb-curation-thumb {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--kg-space-1);
  padding: var(--kg-space-1);
  border: 1px solid var(--kg-line);
  border-radius: var(--kg-radius-control);
  background: var(--kg-panel);
  text-align: start;
  font-size: var(--kg-fs-caption);
}
.wb-curation-thumb img {
  width: 100%;
  aspect-ratio: 1;
  object-fit: contain;
  background: var(--kg-canvas);
  border-radius: var(--kg-radius-code);
}
.wb-curation-thumb .kg-row { gap: var(--kg-space-1); flex-wrap: wrap; }
.wb-curation-thumb.excluded img { opacity: 0.55; }
.wb-curation-thumb.excluded .kg-clip { text-decoration: line-through; color: var(--kg-muted); }
.wb-curation-thumb:hover { border-color: var(--kg-line-strong); background: var(--kg-press); }
.wb-curation-thumb[aria-pressed="true"] {
  border-color: var(--kg-mark-iolite);
  background: var(--kg-wash-iolite);
}
.wb-curation-preview {
  position: relative;
  height: clamp(12rem, 30vh, 23rem);
  background: var(--kg-panel);
  border-radius: var(--kg-radius-control);
  overflow: hidden;
  cursor: zoom-in;
}
.wb-curation-preview.enlarged { height: 74vh; cursor: auto; }
.wb-curation-preview img { width: 100%; height: 100%; object-fit: contain; }
.wb-curation-mask { position: absolute; inset: 0; opacity: 0.45; }
.wb-curation-preview > span {
  position: absolute;
  display: grid;
  padding: var(--kg-space-1);
  border-radius: var(--kg-radius-code);
  inset-block-end: var(--kg-space-2);
  inset-inline-end: var(--kg-space-2);
  color: var(--kg-text);
  background-color: var(--kg-card);
}
.wb-curation-tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--kg-space-1);
  max-height: 15rem;
  overflow-y: auto;
}
.wb-curation-tags .wb-tag-chip {
  display: inline-flex;
  align-items: center;
  gap: var(--kg-space-1);
  padding-inline: var(--kg-space-2);
  border: 1px solid var(--kg-line);
  border-radius: var(--kg-radius-code);
  background: var(--kg-code);
  font-size: var(--kg-fs-caption);
  min-height: var(--kg-control-small);
  max-width: 100%;
}
.wb-curation-tags button {
  display: grid;
  place-items: center;
  min-width: var(--kg-control-small);
  align-self: stretch;
  margin-inline-end: calc(-1 * var(--kg-space-2));
  color: var(--kg-muted);
}
.wb-curation-tags button:hover { color: var(--kg-ink-coral); background: var(--kg-wash-coral); }
.wb-curation-stages { grid-template-columns: minmax(13rem, 1fr) minmax(0, 3fr); }
.wb-curation-stages .kg-item[aria-current] { color: var(--kg-ink-iolite); }
@media (max-width: 1079px) {
  .wb-curation-studio { grid-template-columns: minmax(0, 1fr); }
  .wb-curation-grid { max-height: 40vh; }
}
@media (max-width: 767px) {
  .wb-curation-top { padding: var(--kg-space-3); }
  .wb-curation-stages { grid-template-columns: minmax(0, 1fr); }
  .wb-curation-stages .kg-list { max-height: 32vh; overflow-y: auto; }
  .wb-curation-facts { font-size: var(--kg-fs-caption); }
  .wb-curation-head-acts { width: 100%; }
  .wb-curation-head-acts > button { flex: 1 1 auto; }
  .wb-curation-studio .kg-seg > button { padding-inline: var(--kg-space-1); }
}
</style>
