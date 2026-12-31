<script setup lang="ts">
import { computed } from 'vue'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import TelemetryPanel from '@/components/TelemetryPanel.vue'
import { useAppStore } from '@/stores/app'
import { jobDot, useDaemonStore } from '@/stores/daemon'

const app = useAppStore()
const daemon = useDaemonStore()

const lineName = computed(() =>
  app.modelMode === 'moss'
    ? 'MOSS-Image'
    : app.modelMode === 'qwen'
      ? 'Qwen-Image-2.1'
      : 'Anima LoRA',
)

const lineRoutes = computed(() => {
  const mode = app.modelMode
  return {
    prep: mode === 'moss' ? '/moss/preprocess' : mode === 'qwen' ? '/qwen/preprocess' : '/preprocess',
    train: mode === 'moss' ? '/moss/train' : mode === 'qwen' ? '/qwen/train' : '/train',
    test: mode === 'moss' ? '/moss/test' : mode === 'qwen' ? '/qwen/test' : '/test',
  }
})

const summary = computed(() => app.telemetry?.summary)

// Four-step line-aware readiness pipeline answering "what should I do next?"
const pipelineSteps = computed(() => {
  const s = summary.value
  const modelsDone = app.modelMode === 'qwen'
    ? Boolean(s?.qwen_model_ready)
    : Boolean(s && s.installed_assets > 0)
  const datasetDone = Boolean(s && s.dataset_images > 0)
  const cacheCount = app.modelMode === 'moss'
    ? (s?.moss_cached ?? 0)
    : app.modelMode === 'qwen'
      ? (s?.qwen_cached ?? 0)
      : Math.min(s?.anima_latents ?? 0, s?.anima_te ?? 0)
  const cacheDone = cacheCount > 0

  const steps = [
    {
      key: 'models',
      label: app.t('home.stepModels'),
      detail: app.modelMode === 'qwen'
        ? app.t(modelsDone ? 'models.installed' : 'models.missing')
        : s ? `${s.installed_assets} / ${s.total_assets}` : '—',
      done: modelsDone,
      to: '/models',
      cta: app.t('nav.models'),
    },
    {
      key: 'curation',
      label: app.t('home.stepData'),
      detail: s ? `${s.dataset_images}` : '—',
      done: datasetDone,
      to: '/curation',
      cta: app.t('nav.curation'),
    },
    {
      key: 'preprocess',
      label: app.t('home.stepCache'),
      detail: s ? `${cacheCount}` : '—',
      done: cacheDone,
      to: lineRoutes.value.prep,
      cta: app.t('nav.preprocess'),
    },
    {
      key: 'train',
      label: app.t('home.stepTrain'),
      detail: daemon.running ? app.t('home.ready') : app.t('home.idle'),
      done: false,
      to: lineRoutes.value.train,
      cta: app.t('home.openTrain'),
    },
  ]
  const currentIdx = steps.findIndex(st => !st.done)
  return steps.map((st, idx) => ({ ...st, current: idx === (currentIdx === -1 ? 3 : currentIdx) }))
})

const nextAction = computed(() => pipelineSteps.value.find(s => s.current) || pipelineSteps.value[3])

function openJobLog(jobId: string) {
  daemon.watchJobLogs(jobId)
  app.consoleOpen = true
}
</script>

<template>
  <div class="kg-page wb-home">
    <!-- Active job or 4-step readiness pipeline — crowned with native .kg-leans > .kg-girl guest -->
    <DragonGirlCompanion
      v-if="daemon.activeJob"
      :line-key="app.modelMode"
      mood="running"
      :size="116"
    >
      <section class="kg-card kg-stack">
        <header>
          <span class="kg-dot busy" />
          <h2>{{ daemon.activeJob.label || daemon.activeJob.method || daemon.activeJob.id }}</h2>
          <span class="kg-badge aquamarine kg-end">
            {{ app.t('state.' + daemon.activeJob.state, daemon.activeJob.state) }}
          </span>
        </header>

        <div class="kg-job">
          <span>{{ daemon.progress?.label || app.t('home.running') }}</span>
          <span class="kg-parts kg-mono">
            <span v-if="daemon.progress?.percent != null">{{ daemon.progress.percent }}%</span>
            <span v-if="daemon.progress?.rate_s_per_step">{{ daemon.progress.rate_s_per_step }}{{ app.t('common.rate') }}</span>
            <span v-if="daemon.progress?.eta">{{ app.t('common.eta') }} {{ daemon.progress.eta }}</span>
          </span>
          <span
            class="kg-progress"
            :class="{ unknown: !daemon.progress || daemon.progress.indeterminate }"
            :style="daemon.progress?.percent != null ? { '--at': `${daemon.progress.percent}%` } : {}"
          />
        </div>

        <div class="kg-acts">
          <button type="button" class="kg-btn main" @click="openJobLog(daemon.activeJob.id)">
            <i class="kg-i kg-i-terminal" />
            {{ app.t('home.openConsole') }}
          </button>
          <button type="button" class="kg-btn stop" @click="daemon.stopJob(daemon.activeJob.id)">
            <i class="kg-i kg-i-stop-filled-alt" />
            {{ app.t('common.stop') }}
          </button>
        </div>
      </section>
    </DragonGirlCompanion>

    <DragonGirlCompanion
      v-else
      :line-key="app.modelMode"
      :mood="daemon.mascotMood"
      :size="116"
    >
      <section class="kg-card kg-stack wb-pipeline-card">
        <header>
          <h2>{{ lineName }}</h2>
          <span class="kg-state kg-caption kg-end">
            <span class="kg-dot" :class="daemon.running ? 'done' : 'away'" />
            {{ app.t(daemon.running ? 'home.ready' : 'home.idle') }}
          </span>
        </header>

        <ol class="kg-steps wb-readiness-steps">
          <li
            v-for="step in pipelineSteps"
            :key="step.key"
            :class="{ done: step.done }"
            :aria-current="step.current ? 'step' : undefined"
          >
            <RouterLink :to="step.to" class="wb-step-link">
              <span>{{ step.label }}</span>
              <small class="kg-caption kg-mono">{{ step.detail }}</small>
            </RouterLink>
          </li>
        </ol>

        <div class="kg-acts end stack">
          <button v-if="!daemon.running" type="button" class="kg-btn" @click="daemon.ensureDaemon()">
            <i class="kg-i kg-i-power" />{{ app.t('queue.startDaemon') }}
          </button>
          <RouterLink class="kg-btn" :to="lineRoutes.test">
            <i class="kg-i kg-i-image" />{{ app.t('nav.mossTest') }}
          </RouterLink>
          <RouterLink class="kg-btn main" :to="nextAction.to">
            {{ nextAction.cta }}
            <i class="kg-i kg-i-arrow-right" />
          </RouterLink>
        </div>
      </section>
    </DragonGirlCompanion>

    <div v-if="app.ready && !app.health.has_torch" class="kg-note waits">
      <i class="kg-i kg-i-information" />
      <div class="words">
        <b>{{ app.t('home.light') }}</b>
        <p>{{ app.t('home.lightHelp') }}</p>
      </div>
      <div class="kg-acts">
        <RouterLink class="kg-btn small" to="/models">{{ app.t('nav.models') }}</RouterLink>
      </div>
    </div>

    <div class="wb-home-columns">
      <section class="kg-group">
        <header>
          <h2 class="kg-label">{{ app.t('home.recent') }}</h2>
          <RouterLink class="kg-link kg-caption" to="/queue">{{ app.t('home.all') }}</RouterLink>
        </header>
        <div class="kg-card flush">
          <div v-if="!daemon.jobs.length" class="kg-empty small">
            <i class="kg-i kg-i-recently-viewed" />
            <b>{{ app.t('queue.empty') }}</b>
            <span>{{ app.t('queue.hint') }}</span>
          </div>
          <div v-else class="kg-list">
            <button
              v-for="job in daemon.jobs.slice(0, 6)"
              :key="job.id"
              type="button"
              class="kg-item press"
              @click="openJobLog(job.id)"
            >
              <span class="kg-dot" :class="jobDot(job.state)" />
              <span class="body">
                <span class="title kg-clip">{{ job.label || job.method || job.id }}</span>
                <span class="sub kg-mono">{{ job.id }}</span>
              </span>
              <span class="fact">{{ app.t('state.' + job.state, job.state) }}</span>
            </button>
          </div>
        </div>
      </section>

      <TelemetryPanel compact />
    </div>
  </div>
</template>

<style scoped>
.wb-readiness-steps {
  margin-block: var(--kg-space-2);
}
.wb-step-link {
  display: grid;
  gap: 2px;
  color: inherit;
  text-decoration: none;
  min-width: 0;
}
.wb-step-link:hover > span {
  color: var(--kg-ink-iolite);
}
.wb-home-columns {
  display: grid;
  gap: var(--kg-space-5);
  align-items: start;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
@media (max-width: 959px) {
  .wb-home-columns { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 767px) {
  .kg-steps.wb-readiness-steps {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--kg-space-3) var(--kg-space-3);
  }
  .kg-steps.wb-readiness-steps > li,
  .kg-steps.wb-readiness-steps > li:not([aria-current]) {
    flex: none;
    min-width: 0;
    grid-template-columns: 24px minmax(0, 1fr);
    align-items: start;
  }
}
</style>
