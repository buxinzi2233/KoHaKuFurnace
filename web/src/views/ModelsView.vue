<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
import { modelMeta } from '@/i18n/modelMeta'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import InlineError from '@/components/InlineError.vue'
import KgDialog from '@/components/KgDialog.vue'
import PathInput from '@/components/PathInput.vue'
import SearchInput from '@/components/SearchInput.vue'
import { workspacePath } from '@/utils/workspacePath'

interface AssetRow {
  id: string
  title: string
  repo: string
  location: string
  custom_path: string
  default_location: string
  is_custom: boolean
  installed: boolean
  size_bytes: number
  gated: boolean
  gated_note: string
  used_by: string
  notes: string
  cli: string
}

interface PackRow {
  id: string
  title: string
  description: string
  cli: string
  installed_count: number
  total_count: number
  installed_bytes: number
  missing_ids: string[]
  missing_cli: string
  has_gated: boolean
  assets: AssetRow[]
}

interface Catalog {
  models_root: string
  default_models_dir: string
  effective_models_dir: string
  symlink_status: {
    path: string
    is_symlink: boolean
    target: string | null
    points_to_custom: boolean
    can_link: boolean
    conflict_reason: string | null
  }
  models_dir: string
  disk: { free_gb: number; total_gb: number; used_pct: number; low_space: boolean }
  hf_auth: { authenticated: boolean; source: string }
  qwen_model?: { dir: string; env_var: string; installed: boolean }
  packs: PackRow[]
}

const app = useAppStore()
const daemon = useDaemonStore()
const catalog = ref<Catalog>()
const loadError = ref('')

function localizeAsset(a: AssetRow): AssetRow {
  const text = modelMeta[app.lang][a.id]
  if (!text) return a
  return {
    ...a,
    title: text.title || a.title,
    used_by: text.usedBy || a.used_by,
    notes: text.notes || a.notes,
    gated_note: a.gated ? text.gatedNote || a.gated_note : '',
  }
}

const packs = computed(() => (catalog.value?.packs || []).map(pack => ({
  ...pack, assets: pack.assets.map(localizeAsset),
})))
const disk = computed(() => catalog.value?.disk)
const diskUsedGb = computed(() =>
  disk.value ? Math.max(0, disk.value.total_gb - disk.value.free_gb) : 0,
)
const auth = computed(() => catalog.value?.hf_auth)
const loading = ref(false)
const downloading = ref(false)
const savingPath = ref(false)
const root = ref('')
const asset = ref<AssetRow>()
const assetPath = ref('')
const link = computed(() => catalog.value?.symlink_status)
const linkAction = computed(() => app.t(link.value?.is_symlink ? 'models.unlink' : 'models.link'))
const confirmingLink = ref(false)
const pathError = ref('')
const busy = computed(() => loading.value || savingPath.value || downloading.value)

watch(() => catalog.value?.models_root, value => { root.value = value ?? '' })

function editAsset(row: AssetRow) {
  asset.value = row
  assetPath.value = row.custom_path || ''
  pathError.value = ''
}

type PathChange = { models_root: string } | { asset_paths: Record<string, string> } | { confirm: true; unlink?: boolean }

async function updatePaths(change: PathChange) {
  if (busy.value) return
  savingPath.value = true
  pathError.value = ''
  try {
    const url = 'confirm' in change ? '/api/models/symlink' : '/api/models/paths'
    catalog.value = await api.post<Catalog>(url, change)
    if ('models_root' in change) root.value = catalog.value.models_root
    asset.value = undefined
    confirmingLink.value = false
    await loadModels()
    void app.refreshGpu()
  } catch (err: any) {
    pathError.value = err.message
  } finally {
    savingPath.value = false
  }
}

function saveAsset(path: string) {
  if (asset.value) updatePaths({ asset_paths: { [asset.value.id]: path.trim() } })
}

const login = 'hf auth login'
const lines = ['all', 'anima', 'moss', 'curation'] as const
const statuses = ['all', 'installed', 'missing', 'gated'] as const
const line = ref<typeof lines[number]>('all')
const status = ref<typeof statuses[number]>('all')
const search = ref('')
function resetFilters() {
  search.value = ''
  line.value = status.value = 'all'
}

const expanded = ref<Record<string, boolean>>({})
const complete = (p: PackRow) => p.total_count > 0 && p.installed_count === p.total_count
const installedPacks = computed(() => packs.value.filter(complete).length)
const installedAssets = computed(() => packs.value.reduce((n, p) => n + p.installed_count, 0))
const totalAssets = computed(() => packs.value.reduce((n, p) => n + p.total_count, 0))

function size(bytes: number) {
  if (bytes >= 1024 ** 3) return (bytes / 1024 ** 3).toFixed(2) + ' GB'
  if (bytes >= 1024 ** 2) return Math.round(bytes / 1024 ** 2) + ' MB'
  return Math.ceil(bytes / 1024) + ' KB'
}

async function loadModels() {
  const lang = app.lang
  loading.value = true
  loadError.value = ''
  try {
    const result = await api.get<Catalog>(`/api/models?lang=${lang}`)
    if (lang === app.lang) catalog.value = result
  } catch (err: any) {
    if (lang === app.lang) {
      selection.value = undefined
      loadError.value = err.message
    }
  } finally {
    if (lang === app.lang) loading.value = false
  }
}

function packLine(id: string) {
  if (id.startsWith('moss')) return 'moss'
  if (id.startsWith('anima') || ['pe', 'cjk'].includes(id)) return 'anima'
  return 'curation'
}

const visible = computed(() => {
  const q = search.value.trim().toLowerCase()
  const matches = (...values: string[]) => values.some(v => v?.toLowerCase().includes(q))
  return packs.value.flatMap(pack => {
    if (line.value !== 'all' && packLine(pack.id) !== line.value) return []
    if (status.value === 'gated' && !pack.has_gated) return []
    const matchPack = !q || matches(pack.id, pack.title, pack.description)
    const rows = pack.assets.filter(a => {
      if (status.value === 'installed' && !a.installed) return false
      if (status.value === 'missing' && a.installed) return false
      if (status.value === 'gated' && !a.gated) return false
      return matchPack || matches(a.id, a.title, a.repo, a.location, a.used_by, a.notes, a.gated_note)
    })
    return rows.length ? [{ pack, rows, plan: packPlan(pack) }] : []
  })
})

watch([line, status, search, () => app.modelMode], () => { expanded.value = {} })
function isOpen(id: string) {
  return expanded.value[id] ?? (line.value !== 'all' || status.value !== 'all' ||
    !!search.value.trim() || id === (app.modelMode === 'moss' ? 'moss-base' : 'anima'))
}
function togglePack(id: string) {
  expanded.value[id] = !isOpen(id)
}
const allOpen = computed(() => visible.value.length > 0 && visible.value.every(({ pack }) => isOpen(pack.id)))
function toggleAll() {
  const open = !allOpen.value
  for (const { pack } of visible.value) expanded.value[pack.id] = open
}

function packPlan(pack: PackRow) {
  const partial = pack.installed_count > 0 && pack.missing_ids.length > 0
  const assets = partial ? pack.assets.filter(a => pack.missing_ids.includes(a.id)) : pack.assets
  // These CLI aliases resolve to a different set than their displayed pack.
  const explicit = !partial && ['pe', 'tagger'].includes(pack.id)
  const ids = assets.map(a => a.id)
  return {
    title: pack.title, assets,
    cli: partial ? pack.missing_cli : explicit ? `make download-model ARGS="${ids.join(' ')}"` : pack.cli,
    request: explicit ? { targets: ids } : { target: pack.id, missing_only: partial },
    action: partial ? 'models.downloadMissing' : complete(pack) ? 'models.redownload' : 'models.downloadPack',
  }
}

const selection = ref<{ pack: string; asset?: string }>()
const plan = computed(() => {
  const pack = packs.value.find(p => p.id === selection.value?.pack)
  if (!pack) return
  if (!selection.value?.asset) return packPlan(pack)
  const a = pack.assets.find(row => row.id === selection.value?.asset)
  if (a) return { title: a.title, assets: [a], cli: a.cli, request: { target: a.id } }
})
const gated = computed(() => plan.value?.assets.some(a => a.gated) && !auth.value?.authenticated)

async function review(pack: string, asset?: string) {
  selection.value = { pack, asset }
  const preview = plan.value?.cli
  await loadModels()
  // A completed download must never turn a missing-only action into a redownload.
  if (selection.value && preview !== plan.value?.cli) {
    selection.value = undefined
    app.toast(app.t('models.changed'), 'amber')
  }
}

async function copyCmd(cmd: string) {
  try {
    await navigator.clipboard.writeText(cmd)
    app.toast(app.t('common.copied', undefined, { item: cmd }))
  } catch {
    app.toast(app.t('models.copyError'), 'amber')
  }
}

async function confirmDownload() {
  if (!plan.value || downloading.value || loading.value) return
  downloading.value = true
  loadError.value = ''
  try {
    const res = await api.post('/api/models/download', { ...plan.value.request, confirm: true })
    selection.value = undefined
    if (res.already_installed) {
      app.toast(app.t('common.installed'))
      await loadModels()
      return
    }
    app.toast(app.t('queue.queued', undefined, { job: app.t('models.job'), id: res.job_id }))
    await daemon.refresh()
    daemon.watchJobLogs(res.job_id)
    app.consoleOpen = true
  } catch (err: any) {
    loadError.value = err.message
  } finally {
    downloading.value = false
  }
}

watch(() => app.lang, loadModels, { immediate: true })
</script>

<template>
  <div class="kg-page wb-models">
    <InlineError :message="loadError" dismissible @dismiss="loadError = ''" />

    <DragonGirlCompanion page-key="models" :size="88">
      <section class="kg-card kg-stack wb-catalog">
      <header class="kg-row wrap">
        <span class="kg-label">{{ app.t('models.catalog') }}</span>
        <span class="kg-caption kg-end">{{ app.t('models.offline') }}</span>
      </header>
      <div v-if="catalog" class="kg-stack close">
        <label for="models-root" class="kg-label">{{ app.t('models.root') }}</label>
        <form class="kg-bar" @submit.prevent="updatePaths({ models_root: root.trim() })">
          <div class="kg-grow wb-models-root">
            <PathInput
              id="models-root"
              v-model="root"
              mode="dir"
              :disabled="busy"
              :placeholder="catalog.models_dir || catalog.default_models_dir"
            />
          </div>
          <button type="submit" class="kg-btn small main" :disabled="busy || root.trim() === catalog.models_root">
            {{ app.t('hw.apply') }}
          </button>
          <button v-if="catalog.models_root" type="button" class="kg-btn small quiet" :disabled="busy"
            @click="updatePaths({ models_root: '' })">{{ app.t('models.reset') }}</button>
        </form>
        <template v-if="link && (catalog.models_root || link.is_symlink)">
          <div class="kg-bar">
            <span class="kg-badge" :class="link.points_to_custom ? 'sage' : 'amber'">
              {{ app.t(link.points_to_custom ? 'models.linked' : link.is_symlink ? 'models.otherLink' : 'models.unlinked') }}
            </span>
            <code v-if="link.target">{{ link.path }} → {{ link.target }}</code>
            <button type="button" class="kg-btn small kg-end" :disabled="busy || root.trim() !== catalog.models_root || (!link.is_symlink && !link.can_link)"
              @click="pathError = ''; confirmingLink = true">
              <i class="kg-i" :class="link.is_symlink ? 'kg-i-unlink' : 'kg-i-connect'" />{{ linkAction }}
            </button>
          </div>
          <p v-if="!link.can_link && !link.is_symlink" class="kg-caption kg-amber">
            {{ app.t('models.conflict') }} {{ link.conflict_reason }}
          </p>
          <p class="kg-caption">{{ app.t('models.linkHelp') }}</p>
        </template>
        <InlineError v-if="pathError && !asset && !confirmingLink" :message="pathError" dismissible @dismiss="pathError = ''" />
      </div>
      <dl v-if="catalog" class="kg-facts">
        <dt>{{ app.t('common.installed') }}</dt>
        <dd class="kg-parts">
          <span>{{ app.t('models.assets') }} <b class="kg-mono kg-num">{{ installedAssets }} / {{ totalAssets }}</b></span>
          <span>{{ app.t('models.packs') }} <b class="kg-mono kg-num">{{ installedPacks }} / {{ packs.length }}</b></span>
        </dd>
        <dt>{{ app.t('models.disk') }}</dt>
        <dd v-if="disk" class="kg-meter" :class="{ high: disk.low_space, full: disk.low_space && disk.used_pct >= 95 }">
          <span class="kg-mono kg-num">{{ diskUsedGb.toFixed(1) }} / {{ disk.total_gb.toFixed(1) }} GB</span>
          <span class="kg-caption">
            {{ app.t('telemetry.diskDetail', undefined, { free: disk.free_gb.toFixed(1), pct: disk.used_pct.toFixed(1) }) }}
          </span>
          <i :style="{ '--at': disk.used_pct + '%' }" />
        </dd>
        <dt>Hugging Face</dt>
        <dd v-if="auth" class="kg-row wrap">
          <span class="kg-badge" :class="auth.authenticated ? 'sage' : 'amber'">
            {{ app.t(auth.authenticated ? 'models.auth' : 'models.noAuth') }}
          </span>
          <span v-if="auth.authenticated" class="kg-caption">{{ app.t('models.source.' + auth.source, auth.source) }}</span>
          <button v-else type="button" class="kg-btn small quiet kg-mono" @click="copyCmd(login)">
            <i class="kg-i kg-i-copy" />{{ login }}
          </button>
        </dd>
      </dl>
      <div v-if="disk?.low_space" class="kg-note waits">
        <i class="kg-i kg-i-warning-alt" />
        <span>{{ app.t('models.lowDisk', undefined, { gb: disk.free_gb.toFixed(1) }) }}</span>
      </div>
      </section>
    </DragonGirlCompanion>

    <section v-if="catalog?.qwen_model" class="kg-card kg-stack close">
      <header class="kg-row wrap">
        <span class="kg-dot" :class="catalog.qwen_model.installed ? 'done' : 'away'" />
        <b>{{ app.t('models.qwenLocalTitle') }}</b>
        <span class="kg-badge" :class="catalog.qwen_model.installed ? 'sage' : 'amber'">
          {{ app.t(catalog.qwen_model.installed ? 'common.installed' : 'models.missing') }}
        </span>
      </header>
      <p class="kg-caption">{{ app.t('models.qwenLocalHint') }}</p>
      <dl class="kg-facts">
        <dt>{{ app.t('models.destination') }}</dt>
        <dd class="kg-mono" :title="catalog.qwen_model.dir">
          {{ workspacePath(catalog.qwen_model.dir, app.health.root) || catalog.qwen_model.dir }}
        </dd>
        <dt>{{ app.t('models.qwenEnvHint') }}</dt>
        <dd><code class="kg-code">{{ catalog.qwen_model.env_var }}</code></dd>
      </dl>
    </section>

    <div class="kg-bar wb-model-filters">
      <div class="kg-seg" role="group" :aria-label="app.t('models.line')">
        <button v-for="key in lines" :key="key" type="button" :aria-pressed="line === key" @click="line = key">
          {{ app.t(key === 'all' ? 'common.all' : 'models.' + key) }}
        </button>
      </div>
      <div class="kg-seg" role="group" :aria-label="app.t('common.status')">
        <button v-for="key in statuses" :key="key" type="button" :aria-pressed="status === key" @click="status = key">
          {{ app.t((key === 'all' || key === 'installed' ? 'common.' : 'models.') + key) }}
        </button>
      </div>
      <SearchInput
        v-model="search"
        :placeholder="app.t('models.search')"
        :aria-label="app.t('models.search')"
      />
      <button type="button" class="kg-btn small quiet" :disabled="!visible.length" @click="toggleAll">
        {{ app.t(allOpen ? 'models.collapse' : 'models.expand') }}
      </button>
      <button type="button" class="kg-btn small" :disabled="busy" @click="loadModels">
        <i class="kg-i kg-i-renew" />{{ app.t('merge.rescan') }}
      </button>
    </div>

    <div v-if="!catalog && loading" class="kg-card kg-bones">
      <span class="kg-bone" style="--w: 40%; --h: 1rem" />
      <span class="kg-bone" style="--w: 90%; --h: 0.8rem" />
    </div>
    <div v-else-if="catalog && !visible.length" class="kg-card kg-empty" role="status">
      <i class="kg-i kg-i-search" />
      <b>{{ app.t('models.empty') }}</b>
      <button type="button" class="kg-btn" @click="resetFilters">{{ app.t('common.resetFilters') }}</button>
    </div>

    <section v-for="{ pack, rows, plan: packAction } in visible" :key="pack.id" class="kg-card flush wb-pack">
      <div class="wb-pack-head">
        <button
          type="button"
          class="wb-pack-toggle"
          :aria-expanded="isOpen(pack.id)"
          @click="togglePack(pack.id)"
        >
          <span class="kg-dot" :class="complete(pack) ? 'done' : 'away'" />
          <b>{{ pack.title }}</b>
          <code class="kg-caption">{{ pack.id }}</code>
          <span class="kg-parts kg-caption kg-mono kg-num">
            <span>{{ pack.installed_count }}/{{ pack.total_count }}</span>
            <span v-if="pack.installed_bytes > 0">{{ size(pack.installed_bytes) }}</span>
          </span>
          <i class="kg-i wb-pack-chevron kg-end" :class="isOpen(pack.id) ? 'kg-i-chevron-up' : 'kg-i-chevron-down'" aria-hidden="true" />
        </button>
        <div class="kg-acts wb-pack-acts">
          <button type="button" class="kg-btn quiet small" :title="packAction.cli" @click="copyCmd(packAction.cli)">
            <i class="kg-i kg-i-copy" />CLI
          </button>
          <button type="button" class="kg-btn small" :disabled="busy" @click="review(pack.id)">
            <i class="kg-i kg-i-download" />{{ app.t(packAction.action) }}
          </button>
        </div>
      </div>

      <div v-if="isOpen(pack.id)" class="wb-pack-body">
        <p v-if="pack.description" class="kg-caption wb-pack-desc">{{ pack.description }}</p>
        <table class="kg-table folds">
          <thead>
            <tr>
              <th>{{ app.t('models.asset') }}</th>
              <th class="num">{{ app.t('common.status') }}</th>
              <th>{{ app.t('models.repo') }}</th>
              <th>{{ app.t('models.destination') }}</th>
              <th class="acts">{{ app.t('models.actions') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in rows" :key="a.id">
              <td class="name" :title="a.notes">
                {{ a.title }}
                <span v-if="a.gated" class="kg-badge amber" :title="a.gated_note">{{ app.t('models.gated') }}</span>
                <div v-if="a.used_by" class="kg-caption">{{ a.used_by }}</div>
              </td>
              <td class="num">
                <span class="kg-badge" :class="{ sage: a.installed }">
                  {{ app.t(a.installed ? 'common.installed' : 'models.missing') }}
                </span>
                <div v-if="a.installed" class="kg-mono kg-caption kg-num">{{ size(a.size_bytes) }}</div>
              </td>
              <td class="kg-mono kg-caption"><span class="wb-repo-label">{{ app.t('models.repo') }}: </span>{{ a.repo }}</td>
              <td>
                <div class="kg-row">
                  <span class="kg-mono kg-caption kg-grow" :title="a.location">
                    {{ workspacePath(a.location, app.health.root) || a.location }}
                  </span>
                  <button type="button" class="kg-btn icon quiet small" :disabled="busy"
                    :aria-label="app.t('models.bind', undefined, { name: a.title })" @click="editAsset(a)">
                    <i class="kg-i kg-i-edit" />
                  </button>
                </div>
                <span v-if="a.is_custom" class="kg-badge amber">{{ app.t('models.custom') }}</span>
              </td>
              <td class="acts">
                <button type="button" class="kg-btn icon quiet small" :title="a.cli"
                  :aria-label="app.t('models.copy', undefined, { name: a.title })" @click="copyCmd(a.cli)">
                  <i class="kg-i kg-i-copy" />
                </button>
                <button type="button" class="kg-btn small" :disabled="busy"
                  :aria-label="`${app.t(a.installed ? 'models.redownload' : 'models.download')} ${a.title}`"
                  @click="review(pack.id, a.id)">
                  {{ app.t(a.installed ? 'models.redownload' : 'models.download') }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <KgDialog
      v-if="asset"
      :open="!!asset"
      wide="36rem"
      :title="app.t('models.bind', undefined, { name: asset.title })"
      @close="!savingPath && (asset = undefined)"
    >
      <p class="kg-caption">{{ app.t('models.bindHelp') }}</p>
      <PathInput
        v-model="assetPath"
        mode="any"
        :placeholder="asset.default_location"
        :aria-label="app.t('models.destination')"
        :disabled="busy"
        @keydown.enter="saveAsset(assetPath)"
      />
      <code class="kg-code">{{ asset.location }}</code>
      <InlineError :message="pathError" dismissible @dismiss="pathError = ''" />
      <template #footer>
        <div class="kg-acts end stack" style="width: 100%">
          <button v-if="asset.custom_path" type="button" class="kg-btn quiet first" :disabled="busy"
            @click="saveAsset('')">{{ app.t('models.reset') }}</button>
          <button type="button" class="kg-btn" :disabled="busy" @click="asset = undefined">{{ app.t('common.cancel') }}</button>
          <button type="button" class="kg-btn main" :disabled="busy || assetPath.trim() === asset.custom_path"
            @click="saveAsset(assetPath)">{{ app.t('hw.apply') }}</button>
        </div>
      </template>
    </KgDialog>

    <ConfirmDialog
      v-if="confirmingLink && link"
      :open="confirmingLink"
      :title="linkAction"
      :confirm-label="linkAction"
      :cancel-label="app.t('common.cancel')"
      :busy="busy"
      @confirm="updatePaths(link.is_symlink ? { confirm: true, unlink: true } : { confirm: true })"
      @cancel="!savingPath && (confirmingLink = false)"
    >
      <code class="kg-code">{{ link.path }} → {{ link.is_symlink ? link.target : catalog?.effective_models_dir }}</code>
      <p>{{ app.t(link.is_symlink ? 'models.unlinkConfirm' : 'models.linkConfirm') }}</p>
      <InlineError :message="pathError" dismissible @dismiss="pathError = ''" />
    </ConfirmDialog>

    <KgDialog
      v-if="plan"
      :open="!!plan"
      :title="app.t('models.confirm', undefined, { name: plan.title })"
      @close="!downloading && (selection = undefined)"
    >
      <p class="kg-muted">{{ app.t('models.warning') }}</p>
      <div v-for="a in plan.assets" :key="a.id">
        <code class="kg-code">{{ a.id }}</code> {{ a.title }}
        <p v-if="a.gated_note" class="kg-caption">{{ a.gated_note }}</p>
        <p v-if="a.notes" class="kg-caption">{{ a.notes }}</p>
      </div>
      <div class="kg-pre">
        <header>{{ app.t('common.cli') }}
          <button type="button" class="kg-btn quiet icon small kg-end" :aria-label="app.t('models.copy', undefined, { name: plan.title })"
            @click="copyCmd(plan.cli)"><i class="kg-i kg-i-copy" /></button>
        </header>
        <pre>{{ plan.cli }}</pre>
      </div>
      <div v-if="disk?.low_space" class="kg-note waits">
        <i class="kg-i kg-i-warning-alt" />
        <span>{{ app.t('models.lowDisk', undefined, { gb: disk.free_gb.toFixed(1) }) }}</span>
      </div>
      <div v-if="gated" class="kg-note waits">
        <i class="kg-i kg-i-warning-alt" />
        <div class="words kg-stack close">
          {{ app.t('models.gatedWarning') }}
          <button type="button" class="kg-btn small kg-mono" @click="copyCmd(login)">
            <i class="kg-i kg-i-copy" />{{ login }}
          </button>
        </div>
      </div>
      <template #footer>
        <div class="kg-acts end stack" style="width: 100%">
          <button type="button" class="kg-btn" :disabled="downloading" @click="selection = undefined">{{ app.t('common.cancel') }}</button>
          <button type="button" class="kg-btn main" :disabled="downloading || loading" :aria-busy="downloading || loading" @click="confirmDownload">
            {{ app.t('models.queue') }}
          </button>
        </div>
      </template>
    </KgDialog>
  </div>
</template>

<style>
.wb-models-root { flex-basis: 14rem; min-width: 0; }
.wb-pack { container-type: inline-size; }
.wb-repo-label { display: none; }
.wb-pack-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--kg-space-2);
  padding: var(--kg-space-2) var(--kg-space-4);
}
.wb-pack-toggle {
  display: flex;
  flex: 1 1 16rem;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--kg-space-2);
  padding: var(--kg-space-1) 0;
  text-align: start;
  color: var(--kg-text);
  cursor: pointer;
}
.wb-pack-toggle:hover b { color: var(--kg-ink-iolite); }
.wb-pack-chevron { color: var(--kg-muted); }
.wb-pack-body {
  padding: var(--kg-space-3) var(--kg-space-4) var(--kg-space-4);
  border-top: 1px solid var(--kg-line);
}
.wb-pack-desc { margin-bottom: var(--kg-space-2); }
.wb-pack :is(td, .wb-pack-toggle) { overflow-wrap: anywhere; }
.wb-pack .kg-table td { padding-block: var(--kg-space-3); }
.wb-pack .kg-table td.acts > .kg-btn { vertical-align: middle; }
.wb-pack .kg-table td.name .kg-caption { font-weight: 400; margin-top: 2px; }
.wb-pack .kg-table td:first-child { padding-inline-start: 0; }
.wb-pack .kg-table th:first-child { padding-inline-start: 0; }
.wb-pack .kg-table .acts { padding-inline-end: 0; }
.wb-pack .kg-table td:nth-child(2) { white-space: nowrap; }
.wb-pack .kg-table td.name { width: 26%; }
.wb-pack .kg-table td:nth-child(3) { width: 19%; }

/* Table columns stop being useful once a path is only a few glyphs wide. */
@container (width < 55rem) {
  .wb-pack .kg-table.folds, .wb-pack .kg-table.folds tbody { display: block; }
  .wb-pack .kg-table.folds thead { display: none; }
  .wb-pack .kg-table.folds tr {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: start;
    gap: var(--kg-space-1) var(--kg-space-3);
    padding-block: var(--kg-space-3);
    border-bottom: 1px solid var(--kg-line);
  }
  .wb-pack .kg-table.folds tr:last-child { border-bottom: 0; }
  .wb-pack .kg-table.folds tr td { width: auto; height: auto; padding: 0; border: 0; min-width: 0; }
  .wb-pack .kg-table.folds tr td:nth-child(2) { text-align: end; }
  .wb-pack .kg-table.folds tr td:nth-child(4) { grid-column: 1; }
  .wb-pack .kg-table.folds tr td.acts { grid-area: 2 / 2 / span 2; align-self: end; }
  .wb-repo-label { display: inline; }
}
@container (width < 34rem) {
  .wb-pack .kg-table.folds tr { grid-template-columns: minmax(0, 1fr); }
  .wb-pack .kg-table.folds tr td.acts { grid-area: auto; }
}

@media (max-width: 767px) {
  .wb-model-filters > :is(.kg-seg, .kg-box) { width: 100%; flex: 1 1 100%; }
  .wb-model-filters .kg-seg > button { padding-inline: var(--kg-space-1); }
  .wb-model-filters > button:first-of-type { margin-inline-start: auto; }
  .wb-catalog .kg-facts { grid-template-columns: minmax(0, 1fr); gap: 4px; }
  .wb-catalog dt:not(:first-child) { margin-top: 6px; }
  .wb-pack-acts { width: 100%; justify-content: end; }
  .wb-pack .kg-table.folds tr { padding-inline: 0; }
  .wb-pack .kg-table.folds td:not(.acts) { grid-column: auto; }
  .wb-pack .kg-table.folds td:nth-child(2) { display: flex; align-items: center; gap: 8px; }
}
</style>
