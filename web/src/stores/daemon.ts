import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'
import { api } from '@/api/client'

export interface DaemonJob {
  config_snapshot?: Record<string, any>
  chain_train?: {
    method: string
    preset: string
    methods_subdir?: string | null
    config_snapshot?: Record<string, any>
  } | null
  not_before?: number | null
  id: string
  kind?: string
  label?: string
  method?: string
  preset?: string
  state: string
  submitted_at?: string
  started_at?: string
  finished_at?: string
  error?: string
  error_summary?: string
  chained_job_id?: string
  argv?: string[]
}

export type JobRecord = DaemonJob

export function jobDot(state: string) {
  if (state === 'running') return 'busy'
  if (state === 'queued' || state === 'paused') return 'waiting'
  if (['error', 'failed', 'errored'].includes(state)) return 'error'
  if (state === 'done' || state === 'ok') return 'done'
  return 'away'
}

export interface MetricPoint {
  step: number | null
  loss: number | null
  lr: number | null
  epoch: number | null
  cmmd: number | null
  ts: number | string | null
}

const terminalStates = new Set(['done', 'ok', 'error', 'failed', 'errored', 'stopped', 'cancelled'])

export interface ProgressSnapshot {
  source?: string
  label?: string
  current?: number
  total?: number
  percent?: number | null
  indeterminate?: boolean
  rate_s_per_step?: number | null
  eta?: string | null
  loss?: number | null
  lr?: number | null
  cmmd?: number | null
}

export type MascotMood = 'idle' | 'running' | 'queued' | 'done' | 'error' | 'empty'

export const useDaemonStore = defineStore('daemon', () => {
  const running = ref(false)
  const paused = ref(false)
  const activeJobId = ref<string | null>(null)
  const jobs = ref<JobRecord[]>([])
  const progress = ref<ProgressSnapshot | null>(null)

  const selectedLogJobId = ref<string | null>(null)
  const logLines = shallowRef<string[]>([])
  const jobMetrics = shallowRef<MetricPoint[]>([])
  const connected = ref(false)

  let eventsEs: EventSource | null = null
  let logEs: EventSource | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | undefined
  let retryDelay = 1500
  let logRequest = 0
  let metricsRequest = 0
  let lastMetricsUpdate = 0
  let metricsPending = false
  let pendingLogChunk: string[] = []
  let logRafId: number | null = null

  function flushPendingLogs() {
    logRafId = null
    if (!pendingLogChunk.length) return
    const next = pendingLogChunk
    pendingLogChunk = []
    logLines.value = [...logLines.value, ...next].slice(-800)
  }

  function clearPendingLogs() {
    if (logRafId !== null && typeof cancelAnimationFrame === 'function') {
      cancelAnimationFrame(logRafId)
    }
    logRafId = null
    pendingLogChunk = []
  }

  function queueLogLines(lines: string[]) {
    pendingLogChunk.push(...lines)
    if (typeof requestAnimationFrame !== 'function') {
      flushPendingLogs()
      return
    }
    if (logRafId === null) {
      logRafId = requestAnimationFrame(flushPendingLogs)
    }
  }

  const activeJob = computed(
    () => jobs.value.find((j) => j.id === activeJobId.value) ?? null,
  )

  const queuedCount = computed(
    () => jobs.value.filter((j) => j.state === 'queued').length,
  )

  const mascotMood = computed<MascotMood>(() => {
    if (activeJob.value && activeJob.value.state === 'running') return 'running'
    if (queuedCount.value > 0) return 'queued'
    const latest = jobs.value[0]
    if (!latest) return 'empty'
    if (latest.state === 'error') return 'error'
    if (latest.state === 'done' || latest.state === 'ok') return 'done'
    return 'idle'
  })

  function applyStatus(data: any) {
    running.value = Boolean(data.running)
    paused.value = Boolean(data.paused)
    activeJobId.value = data.active_job_id || null
    jobs.value = data.jobs || []
    if (data.progress) {
      progress.value = data.progress
    } else if (!activeJobId.value) {
      progress.value = null
    }
    const selected = selectedLogJobId.value
    const state = jobs.value.find(j => j.id === selected)?.state
    if (selected && state === 'running' && !metricsPending && Date.now() - lastMetricsUpdate >= 5000) {
      refreshMetrics()
    }
    if (activeJobId.value && !selectedLogJobId.value) {
      watchJobLogs(activeJobId.value)
    }
  }

  async function refresh() {
    try {
      const data = await api.get('/api/daemon/status')
      applyStatus(data)
    } catch {
      running.value = false
    }
  }

  function connectEvents() {
    if (eventsEs || reconnectTimer !== undefined || typeof EventSource === 'undefined') return
    const source = new EventSource('/api/daemon/events')
    eventsEs = source
    source.addEventListener('status', (ev: MessageEvent) => {
      if (source !== eventsEs) return
      retryDelay = 1500
      connected.value = true
      try {
        applyStatus(JSON.parse(ev.data))
      } catch {
        // ignore parse glitch
      }
    })
    source.onerror = () => {
      if (source !== eventsEs) return
      source.close()
      eventsEs = null
      connected.value = false
      reconnectTimer = setTimeout(() => {
        reconnectTimer = undefined
        connectEvents()
      }, retryDelay)
      retryDelay = Math.min(retryDelay * 2, 15000)
    }
  }

  function disconnectEvents() {
    clearTimeout(reconnectTimer)
    reconnectTimer = undefined
    retryDelay = 1500
    connected.value = false
    logRequest++
    metricsRequest++
    metricsPending = false
    selectedLogJobId.value = null
    eventsEs?.close()
    eventsEs = null
    logEs?.close()
    logEs = null
    clearPendingLogs()
  }

  async function watchJobLogs(jobId: string) {
    if (logEs && selectedLogJobId.value === jobId) return
    const request = ++logRequest
    if (selectedLogJobId.value !== jobId) jobMetrics.value = []
    selectedLogJobId.value = jobId
    refreshMetrics()
    logEs?.close()
    logEs = null
    clearPendingLogs()
    logLines.value = []

    try {
      const detail = await api.get(`/api/daemon/jobs/${jobId}`)
      if (request !== logRequest) return
      if (detail.progress) {
        progress.value = detail.progress
      }
      // Live streams replay stdout from byte zero, including the detail tail.
      if (terminalStates.has(detail.job?.state) || typeof EventSource === 'undefined') {
        logLines.value = detail.log_tail ? detail.log_tail.split(/\r?\n/).slice(-400) : []
        return
      }
    } catch {
      // job log not created yet
    }

    if (request !== logRequest || typeof EventSource === 'undefined') return
    const source = new EventSource(`/api/daemon/jobs/${jobId}/logs`)
    logEs = source
    source.onopen = () => {
      if (source === logEs) {
        clearPendingLogs()
        logLines.value = []
      }
    }
    source.addEventListener('log', (ev: MessageEvent) => {
      if (source !== logEs) return
      try {
        const d = JSON.parse(ev.data)
        if (Array.isArray(d.lines) && d.lines.length) {
          queueLogLines(d.lines)
        }
      } catch {
        // ignore
      }
    })
    source.addEventListener('progress', (ev: MessageEvent) => {
      if (source !== logEs) return
      try {
        progress.value = JSON.parse(ev.data)
      } catch {
        // ignore
      }
    })
    source.addEventListener('done', () => {
      if (source !== logEs) return
      flushPendingLogs()
      refreshMetrics()
      refresh()
      source.close()
      logEs = null
    })
  }

  async function ensureDaemon() {
    await api.post('/api/daemon/ensure')
    await refresh()
  }

  async function startQueue() {
    await api.post('/api/daemon/queue/start')
    await refresh()
  }

  async function pauseQueue() {
    await api.post('/api/daemon/queue/pause')
    await refresh()
  }

  async function stopJob(jobId: string) {
    await api.post(`/api/daemon/jobs/${jobId}/stop`)
    await refresh()
  }

  async function pauseJob(jobId: string, releaseModel = false) {
    await api.post(`/api/daemon/jobs/${jobId}/pause`, { release_model: releaseModel })
    await refresh()
  }

  async function resumeJob(jobId: string) {
    await api.post(`/api/daemon/jobs/${jobId}/resume`)
    await refresh()
  }

  function refreshMetrics() {
    const jobId = selectedLogJobId.value
    // Keep the last good sample if the metrics endpoint is temporarily unavailable.
    if (jobId) void fetchJobMetrics(jobId).catch(() => {})
  }

  async function fetchJobMetrics(jobId: string) {
    const request = ++metricsRequest
    lastMetricsUpdate = Date.now()
    metricsPending = true
    try {
      const { points } = await api.get<{ points: MetricPoint[] }>('/api/daemon/jobs/' + jobId + '/metrics')
      if (request === metricsRequest) jobMetrics.value = points || []
      return points
    } finally {
      if (request === metricsRequest) metricsPending = false
    }
  }

  return {
    running,
    paused,
    activeJobId,
    activeJob,
    jobs,
    queuedCount,
    progress,
    selectedLogJobId,
    logLines,
    jobMetrics,
    connected,
    mascotMood,
    refresh,
    connectEvents,
    disconnectEvents,
    watchJobLogs,
    ensureDaemon,
    startQueue,
    pauseQueue,
    stopJob,
    pauseJob,
    resumeJob,
    fetchJobMetrics,
    refreshMetrics,
  }
})
