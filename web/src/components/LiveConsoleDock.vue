<script setup lang="ts">
import TelemetryPanel from '@/components/TelemetryPanel.vue'
import KgDialog from '@/components/KgDialog.vue'
import KgSelect from '@/components/KgSelect.vue'
import InlineError from '@/components/InlineError.vue'
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import MetricsChart from '@/components/MetricsChart.vue'
import JobActions from '@/components/JobActions.vue'
import { useAppStore } from '@/stores/app'
import { jobDot, useDaemonStore } from '@/stores/daemon'
import { api, mediaUrl } from '@/api/client'

const app = useAppStore()
const daemon = useDaemonStore()
const route = useRoute()

const activeTab = ref<'logs' | 'queue' | 'metrics' | 'samples'>('logs')
const autoScroll = ref(true)
const termEl = ref<HTMLElement | null>(null)
const samples = ref<Array<{ path: string; name: string; folder: string }>>([])
const lightbox = ref<string | null>(null)

const jobId = computed(() => daemon.selectedLogJobId || daemon.activeJobId)
const scope = ref<'job' | 'all'>(jobId.value ? 'job' : 'all')
const groups = ref<Array<{ folder: string; label: string; count: number }>>([])
const folder = ref('')
const matched = ref<string | null>(null)
const loading = ref(false)
const sampleError = ref('')
const actionError = ref('')
let request = 0

const onHome = computed(() => route?.path === '/')
const onQueue = computed(() => route?.path === '/queue')

const jobOptions = computed(() =>
  daemon.jobs.slice(0, 20).map(job => ({
    value: job.id,
    label: job.label || job.method || job.id,
    description: `${app.t('state.' + job.state, job.state)}, ${job.id.slice(-6)}`,
    dot: jobDot(job.state),
  })),
)

const folderOptions = computed(() => [
  { value: '', label: app.t('console.folders') },
  ...groups.value.map(group => ({
    value: group.folder,
    label: `${group.label} (${group.count})`,
  })),
])

async function refreshSamples() {
  const seq = ++request
  loading.value = true
  sampleError.value = ''
  const query = new URLSearchParams()
  if (scope.value === 'job' && jobId.value) query.set('job_id', jobId.value)
  else if (folder.value) query.set('folder', folder.value)
  query.set('limit', '24')
  try {
    const res = await api.get('/api/samples?' + query)
    if (seq !== request) return
    samples.value = res.items || []
    groups.value = res.groups || []
    matched.value = res.matched_job_folder || null
    if (folder.value && !groups.value.some(g => g.folder === folder.value)) folder.value = ''
  } catch (err: any) {
    if (seq === request) sampleError.value = err.message
  } finally {
    if (seq === request) loading.value = false
  }
}

watch(jobId, id => { scope.value = id ? 'job' : 'all' })
watch([activeTab, jobId, scope, folder], () => {
  request++
  samples.value = []
  matched.value = null
  if (activeTab.value === 'samples') refreshSamples()
})

watch(
  [() => daemon.logLines, termEl, autoScroll],
  ([, terminal, follow]) => {
    if (follow && terminal) terminal.scrollTop = terminal.scrollHeight
  },
  { flush: 'post' },
)

watch(activeTab, tab => {
  if (tab === 'metrics') daemon.refreshMetrics()
})

function lineClass(line: string): string {
  const low = line.toLowerCase()
  if (low.includes('error') || low.includes('traceback') || low.includes('failed')) {
    return 'kg-coral'
  }
  if (low.includes('warning') || low.includes('warn:')) return 'kg-amber'
  if (low.includes('saved') || low.includes('done') || low.includes('passed')) {
    return 'kg-sage'
  }
  return ''
}

const classifiedLogs = computed(() =>
  daemon.logLines.map(text => ({ text, cls: lineClass(text) })),
)

async function copyLogs() {
  try {
    await navigator.clipboard.writeText(daemon.logLines.join('\n'))
    app.toast(app.t('console.copied'), 'sage')
  } catch {
    app.toast(app.t('common.copyError'), 'amber')
  }
}

const activeTitle = computed(() => {
  if ((activeTab.value === 'metrics' || (activeTab.value === 'samples' && scope.value === 'job')) && daemon.selectedLogJobId) {
    return daemon.jobs.find(j => j.id === daemon.selectedLogJobId)?.label || daemon.selectedLogJobId
  }
  if (daemon.activeJob) {
    return daemon.activeJob.label || daemon.activeJob.method || daemon.activeJob.id
  }
  return app.t('state.idle')
})

function selectJob(id: string) {
  if (!id) return
  daemon.watchJobLogs(id)
  if (activeTab.value === 'metrics') daemon.refreshMetrics()
}
</script>

<template>
  <section class="wb-console" :aria-label="app.t('nav.console')">
    <div class="kg-head fused">
      <div class="kg-tabs on-panel" role="tablist" :aria-label="app.t('nav.console')">
        <button
          type="button"
          class="kg-tab"
          role="tab"
          :aria-selected="activeTab === 'logs'"
          @click="activeTab = 'logs'"
        >
          <i class="kg-i kg-i-terminal" />
          <span>{{ app.t('nav.console') }}</span>
        </button>
        <button
          type="button"
          class="kg-tab"
          role="tab"
          :aria-selected="activeTab === 'metrics'"
          @click="activeTab = 'metrics'"
        >
          <i class="kg-i kg-i-activity" />
          <span>{{ app.t('metrics.title') }}</span>
        </button>
        <button
          type="button"
          class="kg-tab"
          role="tab"
          :aria-selected="activeTab === 'queue'"
          @click="activeTab = 'queue'"
        >
          <i class="kg-i kg-i-list" />
          <span>{{ app.t('nav.queue') }}</span>
          <span v-if="daemon.jobs.length" class="kg-count still">{{ daemon.jobs.length }}</span>
        </button>
        <button
          type="button"
          class="kg-tab"
          role="tab"
          :aria-selected="activeTab === 'samples'"
          @click="activeTab = 'samples'"
        >
          <i class="kg-i kg-i-image" />
          <span>{{ app.t('console.samples') }}</span>
        </button>
      </div>

      <div class="kg-row kg-end wb-console-tools">
        <KgSelect
          v-if="activeTab === 'logs' && daemon.jobs.length"
          class="wb-console-job"
          :model-value="jobId || ''"
          :options="jobOptions"
          :placeholder="app.t('console.selectJob')"
          :aria-label="app.t('console.selectJob')"
          @update:model-value="selectJob"
        />
        <span class="kg-state kg-caption">
          <span class="kg-dot" :class="daemon.activeJob ? 'busy' : daemon.running ? 'done' : 'away'" />
          <span class="kg-clip" :title="activeTitle">{{ activeTitle }}</span>
        </span>
        <button
          v-if="activeTab === 'logs'"
          type="button"
          class="kg-btn quiet small"
          :aria-pressed="autoScroll"
          @click="autoScroll = !autoScroll"
        >
          {{ autoScroll ? app.t('console.follow') : app.t('console.paused') }}
        </button>
        <button
          v-if="activeTab === 'logs'"
          type="button"
          class="kg-btn icon quiet small"
          :aria-label="app.t('console.copy')"
          @click="copyLogs"
        >
          <i class="kg-i kg-i-copy" />
        </button>
      </div>
      <button
        type="button"
        class="kg-btn icon quiet small flush-end"
        :aria-label="app.t('console.collapse')"
        @click="app.consoleOpen = false"
      >
        <i class="kg-i kg-i-chevron-down" />
      </button>
    </div>

    <!-- Tab 1: Live Terminal Logs -->
    <div v-if="activeTab === 'logs'" class="wb-console-body wb-logs wb-tab-panel">
      <div v-if="daemon.progress" class="kg-job">
        <span>{{ daemon.progress.label || app.t('state.running') }}</span>
        <span class="kg-parts kg-mono">
          <span v-if="daemon.progress.percent != null">{{ daemon.progress.percent }}%</span>
          <span v-if="daemon.progress.rate_s_per_step">{{ daemon.progress.rate_s_per_step }}{{ app.t('common.rate') }}</span>
          <span v-if="daemon.progress.eta">{{ app.t('common.eta') }} {{ daemon.progress.eta }}</span>
        </span>
        <span
          class="kg-progress"
          :class="{ unknown: daemon.progress.indeterminate }"
          :style="daemon.progress.percent != null ? { '--at': `${daemon.progress.percent}%` } : {}"
        />
      </div>

      <pre ref="termEl" class="kg-term"><template v-if="classifiedLogs.length"><div v-for="(ln, idx) in classifiedLogs" :key="idx" :class="ln.cls">{{ ln.text }}</div></template><span v-else class="kg-muted">{{ app.t('console.empty') }}</span></pre>
    </div>

    <!-- Tab 2: Live Metrics -->
    <div v-else-if="activeTab === 'metrics'" class="wb-console-body wb-tab-panel">
      <div class="kg-stack">
        <div v-if="daemon.jobs.length" class="kg-bar">
          <KgSelect
            class="wb-console-job"
            :model-value="jobId || ''"
            :options="jobOptions"
            :placeholder="app.t('console.selectJob')"
            :aria-label="app.t('console.selectJob')"
            @update:model-value="selectJob"
          />
          <button type="button" class="kg-btn quiet small kg-end flush-end" @click="daemon.refreshMetrics()">
            <i class="kg-i kg-i-renew" />
            {{ app.t('common.refresh') }}
          </button>
        </div>
        <MetricsChart :points="daemon.jobMetrics" />
      </div>
    </div>

    <!-- Tab 3: Compact Queue -->
    <div v-else-if="activeTab === 'queue'" class="wb-console-body kg-stack wb-tab-panel">
      <div v-if="onQueue" class="kg-note">
        <i class="kg-i kg-i-information" />
        <span class="words">{{ app.t('console.queueAbove') }}</span>
        <button type="button" class="kg-btn small" @click="activeTab = 'logs'">
          {{ app.t('console.viewLogs') }}
        </button>
      </div>
      <template v-else>
        <InlineError :message="actionError" dismissible @dismiss="actionError = ''" />
        <div class="kg-row wrap">
          <button
            v-if="!daemon.running"
            type="button"
            class="kg-btn main small"
            @click="daemon.ensureDaemon()"
          >
            <i class="kg-i kg-i-play" />
            {{ app.t('queue.startDaemon') }}
          </button>
          <template v-else>
            <button
              v-if="daemon.paused"
              type="button"
              class="kg-btn main small"
              @click="daemon.startQueue()"
            >
              <i class="kg-i kg-i-play" />
              {{ app.t('queue.resume') }}
            </button>
            <button
              v-else
              type="button"
              class="kg-btn small"
              @click="daemon.pauseQueue()"
            >
              <i class="kg-i kg-i-pause" />
              {{ app.t('queue.pause') }}
            </button>
          </template>
          <button type="button" class="kg-btn quiet small kg-end flush-end" @click="daemon.refresh()">
            <i class="kg-i kg-i-renew" />
            {{ app.t('common.refresh') }}
          </button>
        </div>

        <div v-if="!daemon.jobs.length" class="kg-empty small">
          <i class="kg-i kg-i-list" />
          <b>{{ app.t('queue.empty') }}</b>
          <span>{{ app.t('queue.history') }}</span>
        </div>
        <div v-else class="kg-card flush">
          <ul class="kg-list">
            <li
              v-for="job in daemon.jobs.slice(0, 20)"
              :key="job.id"
              class="kg-item press"
              :aria-selected="daemon.selectedLogJobId === job.id"
              @click="daemon.watchJobLogs(job.id)"
            >
              <span class="kg-dot" :class="jobDot(job.state)" />
              <span class="body">
                <span class="title kg-clip">{{ job.label || job.method || job.id }}</span>
                <span class="sub kg-parts">
                  <span class="kg-mono">{{ job.id }}</span>
                  <span>{{ app.t('state.' + job.state, job.state) }}</span>
                </span>
              </span>
              <div class="acts wb-job-jump" @click.stop>
                <button
                  type="button"
                  class="kg-btn quiet small"
                  :title="app.t('console.viewLogs')"
                  @click="daemon.watchJobLogs(job.id); activeTab = 'logs'"
                >
                  <i class="kg-i kg-i-terminal" />{{ app.t('console.viewLogs') }}
                </button>
                <button
                  type="button"
                  class="kg-btn quiet small"
                  :title="app.t('console.viewMetrics')"
                  @click="daemon.watchJobLogs(job.id); activeTab = 'metrics'"
                >
                  <i class="kg-i kg-i-activity" />{{ app.t('console.viewMetrics') }}
                </button>
                <button
                  type="button"
                  class="kg-btn quiet small"
                  :title="app.t('console.viewSamples')"
                  @click="daemon.watchJobLogs(job.id); scope = 'job'; activeTab = 'samples'"
                >
                  <i class="kg-i kg-i-image" />{{ app.t('console.viewSamples') }}
                </button>
                <JobActions :job="job" compact @error="actionError = $event" />
              </div>
            </li>
          </ul>
        </div>
      </template>
    </div>

    <!-- Tab 4: Samples & GPU Telemetry -->
    <div v-else class="wb-console-body wb-tab-panel">
      <div class="kg-stack">
        <div class="kg-bar">
          <div class="kg-seg" role="group" :aria-label="app.t('console.recent')">
            <button type="button" :aria-pressed="scope === 'job'" :disabled="!jobId" @click="scope = 'job'">
              {{ app.t('console.currentJob') }}
            </button>
            <button type="button" :aria-pressed="scope === 'all'" @click="scope = 'all'">
              {{ app.t('console.allSamples') }}
            </button>
          </div>
          <KgSelect
            v-if="scope === 'job' && daemon.jobs.length"
            class="wb-console-job"
            :model-value="jobId || ''"
            :options="jobOptions"
            :placeholder="app.t('console.selectJob')"
            :aria-label="app.t('console.selectJob')"
            @update:model-value="selectJob"
          />
          <span v-if="scope === 'job' && matched" class="kg-badge sage" style="max-width: 100%" :title="matched">
            <span class="kg-clip">{{ matched }}</span>
          </span>
          <KgSelect
            v-if="scope === 'all' && groups.length"
            class="wb-console-job"
            :model-value="folder"
            :options="folderOptions"
            :aria-label="app.t('console.folders')"
            @update:model-value="folder = $event"
          />
          <button type="button" class="kg-btn quiet small kg-end flush-end" :disabled="loading" @click="refreshSamples">
            <i class="kg-i kg-i-renew" />
            {{ app.t('common.refresh') }}
          </button>
        </div>

        <InlineError :message="sampleError" :retry-label="app.t('common.refresh')" @retry="refreshSamples" />
        <div v-if="!sampleError && loading && !samples.length" class="kg-bone" aria-busy="true" />
        <div v-else-if="!sampleError && !samples.length" class="kg-empty small">
          <i class="kg-i kg-i-image" />
          <span>{{ app.t(scope === 'job' ? 'console.noJobSamples' : 'console.noSamples') }}</span>
        </div>
        <div v-else-if="samples.length" class="wb-gallery">
          <button
            v-for="item in samples"
            :key="item.path"
            type="button"
            class="wb-thumb"
            @click="lightbox = item.path"
          >
            <img :src="mediaUrl(item.path)" :alt="item.name" loading="lazy" decoding="async" />
            <span class="kg-caption kg-clip kg-mono">{{ item.name }}</span>
          </button>
        </div>
        <TelemetryPanel v-if="!onHome" compact />
      </div>
    </div>

    <!-- Lightbox modal -->
    <KgDialog
      v-if="lightbox"
      :open="!!lightbox"
      wide="52rem"
      :aria-label="lightbox"
      @close="lightbox = null"
    >
      <template #header><h3 class="kg-mono kg-clip">{{ lightbox }}</h3></template>
      <img class="wb-lightbox-img" :src="mediaUrl(lightbox)" :alt="lightbox" decoding="async" />
      <template #footer>
        <button type="button" class="kg-btn" @click="lightbox = null">
          {{ app.t('common.close') }}
        </button>
      </template>
    </KgDialog>
  </section>
</template>

<style>
/* Live console dock using native reverse-rounded .kg-tabs.on-panel */
.wb-console {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--kg-panel);
  border-top: 1px solid var(--kg-line-strong);
}
.wb-console > .kg-head { padding-inline: var(--wb-inset); gap: var(--kg-space-2); }
.wb-console > .kg-head > .kg-tabs { flex: 1 1 auto; }
.wb-console > .kg-head > .kg-row { flex: none; }
.wb-console-tools .kg-clip { max-width: 14rem; }
.wb-console-job {
  width: auto;
  min-width: 11rem;
  max-width: min(20rem, 100%);
  min-height: var(--kg-control-small);
  font-size: var(--kg-fs-caption);
}
.wb-job-jump { display: flex; align-items: center; gap: 2px; flex-wrap: nowrap; }
.wb-console .kg-term { min-height: 0; flex: 1; }
.wb-console .kg-term > div { content-visibility: auto; contain-intrinsic-size: auto 1.5em; }
.wb-console .wb-logs { display: flex; flex-direction: column; gap: var(--kg-space-2); }
@media (max-width: 1099px) {
  .wb-console .kg-state { display: none; }
}
@media (max-width: 959px) {
  .wb-console .kg-tab { padding-inline: var(--kg-space-2); }
  .wb-console .kg-tab > :is(.kg-i, .kg-count) { display: none; }
}
@media (max-width: 767px) {
  .wb-console > .kg-head.fused {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: var(--kg-space-1);
    padding-block: var(--kg-space-1) 0;
  }
  .wb-console > .kg-head.fused .wb-console-tools { grid-area: 2 / 1 / 3 / -1; padding-bottom: var(--kg-space-1); }
  .wb-console-tools:not(:has(button)) { display: none; }
}
.wb-console-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding: 12px var(--wb-inset);
}
</style>
