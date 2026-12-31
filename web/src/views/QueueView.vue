<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import JobActions from '@/components/JobActions.vue'
import MetricsChart from '@/components/MetricsChart.vue'
import QueuePipelineDialog from '@/components/QueuePipelineDialog.vue'
import { useAppStore } from '@/stores/app'
import { jobDot, useDaemonStore } from '@/stores/daemon'

const app = useAppStore()
const daemon = useDaemonStore()
const filter = ref<'all' | 'active' | 'done' | 'error'>('all')

const selectedJob = computed(() => daemon.jobs.find(job => job.id === daemon.selectedLogJobId))

const compose = ref(false)
const now = ref(Date.now() / 1000)
const snapshots = computed(() => [
  { title: 'queue.snapshot', data: selectedJob.value?.config_snapshot },
  { title: 'queue.snapshotTrain', data: selectedJob.value?.chain_train?.config_snapshot },
].filter(item => item.data && Object.keys(item.data).length))

function startTime(seconds: number) {
  return new Date(seconds * 1000).toTimeString().slice(0, 5)
}

function formatSubmitted(value: unknown) {
  if (value == null || value === '') return '—'
  const n = typeof value === 'number' ? value : /^\d+(?:\.\d+)?$/.test(String(value).trim()) ? Number(value) : NaN
  if (Number.isFinite(n)) {
    const ms = n > 1e11 ? n : n * 1000
    return new Date(ms).toLocaleString(app.lang === 'cn' ? 'zh-CN' : app.lang === 'ja' ? 'ja-JP' : app.lang === 'ko' ? 'ko-KR' : 'en-US', {
      month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
    })
  }
  const d = new Date(String(value))
  return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString()
}

const isActive = (state: string) => state === 'running' || state === 'queued' || state === 'paused'
const isDone = (state: string) => state === 'done' || state === 'ok'
const isError = (state: string) => jobDot(state) === 'error'

const counts = computed(() => ({
  all: daemon.jobs.length,
  active: daemon.jobs.filter(j => isActive(j.state)).length,
  done: daemon.jobs.filter(j => isDone(j.state)).length,
  error: daemon.jobs.filter(j => isError(j.state)).length,
}))

const visibleJobs = computed(() => {
  return daemon.jobs.filter((j) => {
    if (filter.value === 'active') return isActive(j.state)
    if (filter.value === 'done') return isDone(j.state)
    if (filter.value === 'error') return isError(j.state)
    return true
  })
})

let timer: ReturnType<typeof setInterval>
onMounted(() => {
  daemon.refresh()
  timer = setInterval(() => {
    if (!document.hidden && daemon.jobs.some(job => job.not_before)) now.value = Date.now() / 1000
  }, 1000)
})
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <div class="kg-page">
    <DragonGirlCompanion page-key="queue" :size="88">
      <section class="kg-card kg-stack">
      <header class="kg-row wrap">
        <span class="kg-badge" :class="!daemon.running ? '' : daemon.paused ? 'amber' : 'aquamarine'">
          {{
            !daemon.running
              ? app.t('state.stopped')
              : daemon.paused
                ? app.t('state.paused')
                : app.t('state.running')
          }}
        </span>
        <span class="kg-caption">{{ app.t('queue.pipelineHint') }}</span>
        <button type="button" class="kg-btn main kg-end" @click="compose = true">
          <i class="kg-i kg-i-add" />{{ app.t('queue.pipelineNew') }}
        </button>
      </header>

      <div class="kg-bar wb-queue-tools">
        <div class="kg-seg" role="group" :aria-label="app.t('queue.state')">
          <button type="button" :aria-pressed="filter === 'all'" @click="filter = 'all'">
            {{ app.t('common.all') }}
            <span class="kg-num">{{ counts.all }}</span>
          </button>
          <button type="button" :aria-pressed="filter === 'active'" @click="filter = 'active'">
            {{ app.t('queue.active') }}
            <span class="kg-num">{{ counts.active }}</span>
          </button>
          <button type="button" :aria-pressed="filter === 'done'" @click="filter = 'done'">
            {{ app.t('state.done') }}
            <span class="kg-num">{{ counts.done }}</span>
          </button>
          <button type="button" :aria-pressed="filter === 'error'" @click="filter = 'error'">
            {{ app.t('state.failed') }}
            <span class="kg-num">{{ counts.error }}</span>
          </button>
        </div>

        <div class="kg-acts kg-end">
          <button v-if="!daemon.running" type="button" class="kg-btn small" @click="daemon.ensureDaemon()">
            <i class="kg-i kg-i-play" />
            {{ app.t('queue.startDaemon') }}
          </button>
          <template v-else>
            <button v-if="daemon.paused" type="button" class="kg-btn small" @click="daemon.startQueue()">
              <i class="kg-i kg-i-play" />
              {{ app.t('queue.resume') }}
            </button>
            <button v-else type="button" class="kg-btn small" @click="daemon.pauseQueue()">
              <i class="kg-i kg-i-pause" />
              {{ app.t('queue.pause') }}
            </button>
          </template>
          <button type="button" class="kg-btn quiet small" @click="daemon.refresh()">
            <i class="kg-i kg-i-renew" />
            {{ app.t('common.refresh') }}
          </button>
        </div>
      </div>
      </section>
    </DragonGirlCompanion>

    <div v-if="!visibleJobs.length" class="kg-card kg-empty" role="status">
      <i class="kg-i" :class="daemon.jobs.length ? 'kg-i-filter' : 'kg-i-list'" />
      <b>{{ app.t(daemon.jobs.length ? 'queue.noMatch' : 'queue.empty') }}</b>
      <button v-if="filter !== 'all'" class="kg-btn" type="button" @click="filter = 'all'">
        {{ app.t('common.resetFilters') }}
      </button>
      <span v-else>{{ app.t('queue.hint') }}</span>
    </div>

    <div v-else class="kg-table-wrap">
      <table class="kg-table folds wb-jobs">
        <thead>
          <tr>
            <th>{{ app.t('queue.job') }}</th>
            <th>{{ app.t('queue.state') }}</th>
            <th>{{ app.t('queue.id') }}</th>
            <th>{{ app.t('queue.submitted') }}</th>
            <th class="acts">{{ app.t('queue.actions') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="job in visibleJobs"
            :key="job.id"
            :aria-selected="daemon.selectedLogJobId === job.id"
            class="wb-job-row"
            @click="daemon.watchJobLogs(job.id)"
          >
            <td class="name">
              {{ job.label || job.method || job.id }}
              <span v-if="job.chain_train" class="kg-badge sapphire">{{ app.t('queue.pipelineChain') }}</span>
              <span v-if="job.chained_job_id" class="kg-badge sage kg-mono">→ {{ job.chained_job_id }}</span>
              <span v-if="job.not_before && job.not_before > now" class="kg-badge amber"
                :title="new Date(job.not_before * 1000).toLocaleString()">
                {{ app.t('queue.scheduled', undefined, { time: startTime(job.not_before) }) }}
              </span>
              <div v-if="job.error_summary" class="kg-coral kg-caption kg-mono kg-clip"
                style="max-width: min(26rem, 48vw)" :title="job.error_summary">{{ job.error_summary }}</div>
            </td>
            <td class="dot">
              <span class="kg-dot" :class="jobDot(job.state)" />
              {{ app.t('state.' + job.state, job.state) }}
            </td>
            <td class="kg-mono">{{ job.id }}</td>
            <td class="kg-caption kg-mono">
              <span class="kg-only-phone wb-phone-label">{{ app.t('queue.submitted') }}:</span>{{ formatSubmitted(job.submitted_at) }}
            </td>
            <td class="acts" @click.stop>
              <div class="kg-acts end">
                <button type="button" class="kg-btn quiet small" @click="daemon.watchJobLogs(job.id)">
                  <i class="kg-i kg-i-terminal" />{{ app.t('queue.logs') }}
                </button>
                <JobActions :job="job" />
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <section v-if="selectedJob && visibleJobs.includes(selectedJob)" class="kg-card kg-stack">
      <header>
        <h3 class="kg-parts kg-mono">
          <span>{{ daemon.selectedLogJobId }}</span>
          <span>stdout.log</span>
        </h3>
      </header>
      <div v-if="selectedJob?.error_summary" class="kg-note failed">
        <i class="kg-i kg-i-warning-alt" />
        <div class="words kg-mono" style="overflow-wrap: anywhere">{{ selectedJob.error_summary }}</div>
      </div>
      <div v-if="snapshots.length" class="kg-form" :class="{ two: snapshots.length > 1 }">
        <div v-for="snapshot in snapshots" :key="snapshot.title" class="kg-stack">
          <h3>{{ app.t(snapshot.title) }}</h3>
          <dl class="kg-facts">
            <template v-for="(value, key) in snapshot.data" :key="key">
              <dt :title="key">{{ key === 'preset' ? app.t('nav.preset') : app.fieldLabel(key) || key }}</dt>
              <dd class="kg-mono">{{ value ?? '—' }}</dd>
            </template>
          </dl>
        </div>
      </div>
      <MetricsChart v-if="daemon.jobMetrics.length >= 2" :points="daemon.jobMetrics" />
      <pre class="kg-term wb-queue-log">{{ daemon.logLines.join('\n') || app.t('queue.noLogs') }}</pre>
    </section>
    <QueuePipelineDialog v-if="compose" :open="compose" @queued="filter = 'all'" @close="compose = false" />
  </div>
</template>

<style scoped>
.wb-queue-tools { border-top: 1px solid var(--kg-line); padding-top: var(--kg-space-3); }
.wb-job-row { cursor: pointer; }
.wb-phone-label { margin-inline-end: var(--kg-space-1); }
.wb-queue-log { max-height: 24rem; }
.wb-jobs td { overflow-wrap: anywhere; }
.wb-jobs .acts { width: auto; }
.wb-jobs .kg-acts { gap: var(--kg-space-1); }
.wb-jobs .kg-badge { white-space: normal; }
@media (max-width: 767px) {
  .wb-queue-tools > .kg-seg { width: 100%; }
  .wb-queue-tools > .kg-seg > button { padding-inline: var(--kg-space-1); flex: 1 1 0; }
  .wb-jobs.kg-table.folds tr { grid-template-columns: minmax(0, 1fr) auto; gap: var(--kg-space-1); }
  .wb-jobs.kg-table.folds td { grid-column: 1 / -1; }
  .wb-jobs.kg-table.folds td.name { grid-column: 1; }
  .wb-jobs.kg-table.folds td.dot { grid-column: 2; align-self: start; }
  .wb-jobs.kg-table.folds td.acts { grid-row: auto; white-space: normal; }
  .wb-jobs .kg-acts { justify-content: start; }
}
</style>
